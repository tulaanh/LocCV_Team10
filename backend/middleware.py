from fastapi import HTTPException


class BodyLimitMiddleware:
    """Enforce actual streamed bytes too, including requests without Content-Length."""
    def __init__(self, app, limit=52 * 1024 * 1024):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        size = 0

        async def limited_receive():
            nonlocal size
            message = await receive()
            if message["type"] == "http.request":
                size += len(message.get("body", b""))
                if size > self.limit:
                    raise HTTPException(413, "Yêu cầu vượt giới hạn 52 MB.")
            return message

        await self.app(scope, limited_receive, send)
