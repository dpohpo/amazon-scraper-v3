"""
Proxy Validator
代理验证器 - 检查代理可用性和响应时间
"""

import asyncio
from datetime import datetime
from typing import Optional

import aiohttp
from loguru import logger

from .models import ProxyInfo, ProxyProtocol, ProxyResponse, ProxyStatus


class ProxyValidator:
    """代理验证器"""

    def __init__(
        self,
        check_url: str = "https://www.amazon.com",
        timeout: int = 10000,
    ):
        self.check_url = check_url
        self.timeout = timeout / 1000  # 转换为秒

    async def validate(self, proxy: ProxyInfo) -> ProxyResponse:
        """验证单个代理"""
        start_time = asyncio.get_event_loop().time()

        try:
            async with aiohttp.ClientSession() as session:
                if proxy.protocol in (ProxyProtocol.HTTP, ProxyProtocol.HTTPS):
                    proxy_url = proxy.url
                    connector = aiohttp.TCPConnector(ssl=False)
                else:  # SOCKS5
                    # SOCKS5 需要 aiosocksy
                    proxy_url = f"socks5://{proxy.host}:{proxy.port}"
                    connector = None

                async with session.get(
                    self.check_url,
                    proxy=proxy_url if connector else None,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    connector=connector,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    },
                ) as response:
                    elapsed = (asyncio.get_event_loop().time() - start_time) * 1000

                    if response.status == 200:
                        proxy.mark_success(elapsed)
                        logger.debug(f"Proxy {proxy.host}:{proxy.port} validated in {elapsed:.0f}ms")
                        return ProxyResponse(
                            success=True,
                            proxy=proxy,
                            response_time_ms=elapsed,
                            status_code=response.status,
                        )
                    else:
                        proxy.mark_failure()
                        logger.warning(
                            f"Proxy {proxy.host}:{proxy.port} returned status {response.status}"
                        )
                        return ProxyResponse(
                            success=False,
                            proxy=proxy,
                            response_time_ms=elapsed,
                            error=f"HTTP {response.status}",
                            status_code=response.status,
                        )

        except asyncio.TimeoutError:
            elapsed = (asyncio.get_event_loop().time() - start_time) * 1000
            proxy.mark_failure()
            logger.warning(f"Proxy {proxy.host}:{proxy.port} timed out")
            return ProxyResponse(
                success=False,
                proxy=proxy,
                response_time_ms=elapsed,
                error="Timeout",
            )

        except Exception as e:
            elapsed = (asyncio.get_event_loop().time() - start_time) * 1000
            proxy.mark_failure()
            logger.error(f"Proxy {proxy.host}:{proxy.port} error: {e}")
            return ProxyResponse(
                success=False,
                proxy=proxy,
                response_time_ms=elapsed,
                error=str(e),
            )

    async def validate_batch(
        self, proxies: list[ProxyInfo], concurrent: int = 10
    ) -> list[ProxyResponse]:
        """批量验证代理"""
        semaphore = asyncio.Semaphore(concurrent)

        async def validate_with_semaphore(proxy: ProxyInfo) -> ProxyResponse:
            async with semaphore:
                return await self.validate(proxy)

        tasks = [validate_with_semaphore(p) for p in proxies]
        return await asyncio.gather(*tasks)

    def is_valid(self, proxy: ProxyInfo, max_age_ms: int = 300000) -> bool:
        """检查代理是否有效（基于缓存）"""
        if proxy.status != ProxyStatus.ACTIVE:
            return False

        if proxy.last_success is None:
            return False

        age = (datetime.now() - proxy.last_success).total_seconds() * 1000
        return age < max_age_ms
