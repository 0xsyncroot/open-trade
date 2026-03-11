"""Entry point for `python -m trading_engine`."""

import uvicorn


def main() -> None:
    uvicorn.run(
        "trading_engine.api.app:app",
        host="0.0.0.0",
        port=8080,
        log_level="info",
    )


if __name__ == "__main__":
    main()
