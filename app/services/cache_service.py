import json
from typing import Any, Optional

from app.core.config import settings
from app.core.redis_client import get_redis


def _workspace_key(workspace_id: int) -> str:
    return f"taskflow:workspace:{workspace_id}"


def _task_list_key(workspace_id: int, fingerprint: str) -> str:
    return f"taskflow:ws:{workspace_id}:tasks:{fingerprint}"


class CacheService:
    def get_workspace_json(self, workspace_id: int) -> Optional[dict[str, Any]]:
        try:
            raw = get_redis().get(_workspace_key(workspace_id))
            if raw:
                return json.loads(raw)
        except Exception:
            return None
        return None

    def set_workspace_json(self, workspace_id: int, data: dict[str, Any]) -> None:
        try:
            get_redis().setex(
                _workspace_key(workspace_id),
                settings.cache_ttl_workspace_seconds,
                json.dumps(data, default=str),
            )
        except Exception:
            pass

    def invalidate_workspace(self, workspace_id: int) -> None:
        try:
            get_redis().delete(_workspace_key(workspace_id))
            for key in get_redis().scan_iter(match=f"taskflow:ws:{workspace_id}:tasks:*"):
                get_redis().delete(key)
        except Exception:
            pass

    def get_task_list_json(self, workspace_id: int, fingerprint: str) -> Optional[dict[str, Any]]:
        try:
            raw = get_redis().get(_task_list_key(workspace_id, fingerprint))
            if raw:
                return json.loads(raw)
        except Exception:
            return None
        return None

    def set_task_list_json(
        self, workspace_id: int, fingerprint: str, data: dict[str, Any]
    ) -> None:
        try:
            get_redis().setex(
                _task_list_key(workspace_id, fingerprint),
                settings.cache_ttl_task_summary_seconds,
                json.dumps(data, default=str),
            )
        except Exception:
            pass
