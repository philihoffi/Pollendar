import asyncio

from src.utils.log_config import setup_logging

setup_logging()

if __name__ == '__main__':
    from src.bot import main
    asyncio.run(main())
