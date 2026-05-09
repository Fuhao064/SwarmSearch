"""Shared memory system for agent communication."""

from typing import Any, Dict, List, Optional, Set, Callable
from dataclasses import dataclass, field
from datetime import datetime
import asyncio
import copy
import json
import logging
from collections import defaultdict

logger = logging.getLogger(__name__)


class _RWLock:
    """Per-key reader-writer lock using asyncio primitives.

    Multiple readers can hold the lock simultaneously.
    Writers get exclusive access.

    Usage is via async context managers that hold the internal lock for the
    entire duration of the protected operation, eliminating race windows
    between acquire and release.
    """

    def __init__(self):
        self._cond = asyncio.Condition()
        self._readers = 0
        self._writer_active = False

    class _ReadContext:
        def __init__(self, lock: "_RWLock"):
            self._lock = lock

        async def __aenter__(self):
            async with self._lock._cond:
                while self._lock._writer_active:
                    await self._lock._cond.wait()
                self._lock._readers += 1
            return self

        async def __aexit__(self, *args):
            async with self._lock._cond:
                self._lock._readers -= 1
                if self._lock._readers == 0:
                    self._lock._cond.notify_all()

    class _WriteContext:
        def __init__(self, lock: "_RWLock"):
            self._lock = lock

        async def __aenter__(self):
            async with self._lock._cond:
                while self._lock._writer_active or self._lock._readers > 0:
                    await self._lock._cond.wait()
                self._lock._writer_active = True
            return self

        async def __aexit__(self, *args):
            async with self._lock._cond:
                self._lock._writer_active = False
                self._lock._cond.notify_all()

    def read_lock(self):
        return self._ReadContext(self)

    def write_lock(self):
        return self._WriteContext(self)


@dataclass
class MemoryEntry:
    """A single entry in shared memory."""
    key: str
    value: Any
    written_by: str
    timestamp: str
    access_count: int = 0
    last_accessed: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    expires_at: Optional[str] = None

    def touch(self):
        """Update access statistics."""
        self.access_count += 1
        self.last_accessed = datetime.now().isoformat()

    def is_expired(self) -> bool:
        """Check if entry has expired."""
        if self.expires_at is None:
            return False
        try:
            expiry = datetime.fromisoformat(self.expires_at)
            return datetime.now() > expiry
        except (ValueError, TypeError):
            return False


@dataclass
class MemoryAccessLog:
    """Log entry for memory access."""
    action: str  # read, write, delete
    key: str
    agent: str
    timestamp: str
    value_size: int = 0


class SharedMemory:
    """Shared memory system for inter-agent communication.

    Uses per-key reader-writer locks to allow concurrent reads
    while ensuring exclusive writes.
    """

    def __init__(self, namespace: str = "default"):
        self.namespace = namespace
        self._data: Dict[str, MemoryEntry] = {}
        self._access_log: List[MemoryAccessLog] = []
        self._locks: Dict[str, _RWLock] = {}
        self._global_lock = asyncio.Lock()
        self._subscribers: Dict[str, List[Callable]] = defaultdict(list)
        self._metrics = {
            "total_writes": 0,
            "total_reads": 0,
            "total_deletes": 0,
            "bytes_written": 0,
            "bytes_read": 0
        }

    def _get_lock(self, key: str) -> _RWLock:
        """Get or create a per-key RWLock. Must be called under _global_lock."""
        if key not in self._locks:
            self._locks[key] = _RWLock()
        return self._locks[key]

    async def write(
        self,
        key: str,
        value: Any,
        agent_name: str,
        tags: Optional[List[str]] = None,
        expires_in: Optional[int] = None
    ) -> bool:
        """Write a value to shared memory."""
        # Acquire per-key write lock
        async with self._global_lock:
            lock = self._get_lock(key)

        async with lock.write_lock():
            timestamp = datetime.now().isoformat()

            # Calculate expiry time if provided
            expires_at = None
            if expires_in:
                expiry = datetime.now().timestamp() + expires_in
                expires_at = datetime.fromtimestamp(expiry).isoformat()

            # Create or update entry
            entry = MemoryEntry(
                key=key,
                value=copy.deepcopy(value),
                written_by=agent_name,
                timestamp=timestamp,
                tags=tags or [],
                expires_at=expires_at
            )

            self._data[key] = entry

            # Update metrics
            value_size = len(json.dumps(value, default=str))
            self._metrics["total_writes"] += 1
            self._metrics["bytes_written"] += value_size

            # Log access
            self._access_log.append(MemoryAccessLog(
                action="write",
                key=key,
                agent=agent_name,
                timestamp=timestamp,
                value_size=value_size
            ))

        # Notify subscribers OUTSIDE the lock to avoid deadlock
        await self._notify_subscribers(key, value, agent_name)

        return True

    async def read(
        self,
        key: str,
        agent_name: str,
        default: Any = None
    ) -> Any:
        """Read a value from shared memory."""
        async with self._global_lock:
            lock = self._get_lock(key)

        async with lock.read_lock():
            entry = self._data.get(key)

            if entry is None:
                return default

            if entry.is_expired():
                del self._data[key]
                return default

            # Update access stats
            entry.touch()

            # Update metrics
            value_size = len(json.dumps(entry.value, default=str))
            self._metrics["total_reads"] += 1
            self._metrics["bytes_read"] += value_size

            # Log access
            self._access_log.append(MemoryAccessLog(
                action="read",
                key=key,
                agent=agent_name,
                timestamp=datetime.now().isoformat(),
                value_size=value_size
            ))

            return copy.deepcopy(entry.value)

    async def delete(
        self,
        key: str,
        agent_name: str
    ) -> bool:
        """Delete a value from shared memory."""
        async with self._global_lock:
            lock = self._get_lock(key)

        async with lock.write_lock():
            if key not in self._data:
                return False

            del self._data[key]

            self._metrics["total_deletes"] += 1

            # Log access
            self._access_log.append(MemoryAccessLog(
                action="delete",
                key=key,
                agent=agent_name,
                timestamp=datetime.now().isoformat()
            ))

            return True

    async def get_all(
        self,
        agent_name: str,
        tag: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get all values from shared memory, optionally filtered by tag."""
        # Snapshot keys under global lock
        async with self._global_lock:
            keys = list(self._data.keys())

        result = {}
        for key in keys:
            async with self._global_lock:
                lock = self._get_lock(key)

            async with lock.read_lock():
                entry = self._data.get(key)
                if entry is None:
                    continue

                if entry.is_expired():
                    del self._data[key]
                    continue

                if tag and tag not in entry.tags:
                    continue

                result[key] = copy.deepcopy(entry.value)
                entry.touch()

        return result

    async def get_keys(
        self,
        agent_name: str,
        pattern: Optional[str] = None
    ) -> List[str]:
        """Get all keys in shared memory, optionally filtered by pattern."""
        async with self._global_lock:
            keys = list(self._data.keys())

            if pattern:
                import fnmatch
                keys = [k for k in keys if fnmatch.fnmatch(k, pattern)]

            return keys

    async def exists(
        self,
        key: str,
        agent_name: str
    ) -> bool:
        """Check if a key exists in shared memory."""
        async with self._global_lock:
            lock = self._get_lock(key)

        async with lock.read_lock():
            entry = self._data.get(key)
            if entry is None:
                return False

            if entry.is_expired():
                del self._data[key]
                return False

            return True

    async def subscribe(
        self,
        key_pattern: str,
        callback: Callable[[str, Any, str], None]
    ):
        """Subscribe to changes on keys matching a pattern."""
        self._subscribers[key_pattern].append(callback)

    async def _notify_subscribers(
        self,
        key: str,
        value: Any,
        agent_name: str
    ):
        """Notify subscribers of a change."""
        import fnmatch

        for pattern, callbacks in self._subscribers.items():
            if fnmatch.fnmatch(key, pattern):
                for callback in callbacks:
                    try:
                        callback(key, value, agent_name)
                    except Exception:
                        pass  # Ignore callback errors

    def get_metrics(self) -> Dict[str, Any]:
        """Get shared memory metrics."""
        return {
            **self._metrics,
            "total_keys": len(self._data),
            "total_access_logs": len(self._access_log),
            "pending_subscriptions": sum(len(cbs) for cbs in self._subscribers.values())
        }

    def get_access_log(
        self,
        agent_name: Optional[str] = None,
        limit: int = 100
    ) -> List[MemoryAccessLog]:
        """Get access log, optionally filtered by agent."""
        logs = self._access_log
        if agent_name:
            logs = [log for log in logs if log.agent == agent_name]
        return logs[-limit:]

    async def clear(self, agent_name: str) -> bool:
        """Clear all data from shared memory."""
        async with self._global_lock:
            self._data.clear()
            self._locks.clear()
            self._access_log.append(MemoryAccessLog(
                action="clear",
                key="*",
                agent=agent_name,
                timestamp=datetime.now().isoformat()
            ))
            return True
