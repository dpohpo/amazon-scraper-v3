"""
Amazon Scraper V3 - CLI Entry Point
命令行入口
"""

import sys
from pathlib import Path

import click


@click.group()
@click.version_option(version="3.0.0", prog_name="amazon-scraper-v3")
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file",
)
@click.option("--debug", is_flag=True, help="Enable debug mode")
@click.pass_context
def cli(ctx: click.Context, config: str | None, debug: bool) -> None:
    """Amazon Scraper V3 - Production-grade Amazon scraper"""
    # 确保项目根目录在路径中
    project_root = Path(__file__).parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    from config import get_config

    # 加载配置
    if config:
        cfg = get_config(Path(config))
    else:
        cfg = get_config()

    # 覆盖 debug 设置
    if debug:
        cfg.app.debug = True

    ctx.ensure_object(dict)
    ctx.obj["config"] = cfg


@cli.command()
@click.option(
    "--asin",
    "-a",
    multiple=True,
    help="ASIN(s) to scrape",
)
@click.option(
    "--url",
    "-u",
    multiple=True,
    help="Product URL(s) to scrape",
)
@click.option(
    "--file",
    "-f",
    type=click.Path(exists=True),
    help="File containing ASINs (one per line)",
)
@click.option(
    "--domain",
    "-d",
    default="us",
    help="Amazon domain (us, cn, jp, uk, de)",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="Output file path",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "csv", "xlsx"]),
    default="json",
    help="Output format",
)
@click.option(
    "--concurrent",
    "-n",
    type=int,
    help="Number of concurrent workers",
)
@click.option(
    "--proxy",
    is_flag=True,
    help="Enable proxy rotation",
)
@click.pass_context
def scrape(
    ctx: click.Context,
    asin: tuple[str, ...],
    url: tuple[str, ...],
    file: str | None,
    domain: str,
    output: str | None,
    output_format: str,
    concurrent: int | None,
    proxy: bool,
) -> None:
    """Scrape Amazon product(s)"""
    import asyncio

    from browser import get_factory, shutdown_factory
    from extractor import AmazonProductParser, build_amazon_url, extract_asin
    from scheduler import get_scheduler, shutdown_scheduler
    from storage import Database, DataExporter

    cfg = ctx.obj["config"]

    # 收集目标 ASINs
    asins = list(asin)

    # 从 URL 提取 ASIN
    for u in url:
        extracted = extract_asin(u)
        if extracted:
            asins.append(extracted)

    # 从文件读取
    if file:
        with open(file, "r") as f:
            asins.extend(line.strip() for line in f if line.strip())

    # 去重
    asins = list(set(asins))

    if not asins:
        click.echo("No ASINs to scrape")
        return

    click.echo(f"Scraping {len(asins)} product(s) from amazon.{domain}...")

    async def scrape_products():
        factory = await get_factory()
        db = Database(cfg.storage.sqlite.path)
        db.connect()

        results = []

        for asin_code in asins:
            try:
                # 创建浏览器
                browser = await factory.create_for_amazon(domain, headless=cfg.browser.launch.headless)

                # 导航到产品页面
                url = build_amazon_url(asin_code, f"amazon.{domain}")
                from actions import NavigateAction, WaitForLoadAction, ActionChain

                chain = ActionChain("scrape_product")
                chain.add(NavigateAction(url))
                chain.add(WaitForLoadAction())

                await chain.execute(browser.page)

                # 解析产品
                parser = AmazonProductParser()
                product = await parser.parse(browser.page, asin_code, url)

                # 保存到数据库
                from storage import ProductData
                product_data = ProductData(
                    asin=product.asin,
                    title=product.title,
                    price=product.price,
                    currency=product.currency,
                    rating=product.rating,
                    reviews_count=product.reviews_count,
                    availability=product.availability.value,
                    bullet_points=product.bullet_points,
                    description=product.description,
                    images=product.images,
                    main_image=product.main_image,
                    bsr=product.bsr,
                    bsr_category=product.bsr_category,
                    url=product.url,
                    domain=product.domain,
                    scraped_at=product.scraped_at,
                )
                db.save_product(product_data)

                results.append(product.to_dict())
                click.echo(f"  ✓ {asin_code}: {product.title[:50]}...")

                await browser.page.close()

            except Exception as e:
                click.echo(f"  ✗ {asin_code}: {e}")
                results.append({"asin": asin_code, "error": str(e)})

        await shutdown_factory()

        # 导出结果
        if output:
            exporter = DataExporter()
            output_path = exporter.export_products(results, output_format, output)
            click.echo(f"\nResults exported to: {output_path}")

        # 统计
        success = sum(1 for r in results if "error" not in r)
        click.echo(f"\nCompleted: {success}/{len(asins)} successful")

    asyncio.run(scrape_products())


@cli.command()
@click.option(
    "--keyword",
    "-k",
    required=True,
    help="Search keyword",
)
@click.option(
    "--domain",
    "-d",
    default="us",
    help="Amazon domain (us, cn, jp, uk, de)",
)
@click.option(
    "--max",
    type=int,
    default=10,
    help="Maximum number of products to extract",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="Output file path",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["json", "csv", "xlsx"]),
    default="json",
    help="Output format",
)
@click.pass_context
def search(
    ctx: click.Context,
    keyword: str,
    domain: str,
    max: int,
    output: str | None,
    output_format: str,
) -> None:
    """Search Amazon and extract products"""
    import asyncio

    from browser import get_factory, shutdown_factory
    from actions import NavigateAction, WaitForLoadAction, ExtractMultipleAction, ActionChain
    from extractor import extract_asin, build_amazon_url

    cfg = ctx.obj["config"]

    click.echo(f"Searching for '{keyword}' on amazon.{domain}...")

    async def search_products():
        factory = await get_factory()
        browser = await factory.create_for_amazon(domain, headless=cfg.browser.launch.headless)

        # 构建搜索 URL
        search_url = f"https://www.amazon.{domain}/s?k={keyword}"

        # 执行搜索
        chain = ActionChain("search")
        chain.add(NavigateAction(search_url))
        chain.add(WaitForLoadAction())

        result = await chain.execute(browser.page)

        if result.is_success():
            # 提取搜索结果中的 ASIN
            # Amazon 搜索结果使用 data-asin 属性
            extract_asins = ExtractMultipleAction({
                "asins": "[data-asin]",
            })
            await extract_asins.execute(browser.page)

            # 这里需要更复杂的解析逻辑
            # 简化实现：使用 JavaScript 提取
            asins = await browser.page.evaluate("""
                () => {
                    const elements = document.querySelectorAll('[data-asin]');
                    return Array.from(elements)
                        .map(el => el.getAttribute('data-asin'))
                        .filter(asin => asin && asin.length === 10)
                        .slice(0, 10);
                }
            """)

            click.echo(f"Found {len(asins)} products")

            # 获取产品详情
            results = []
            for asin_code in asins[:max]:
                try:
                    url = build_amazon_url(asin_code, f"amazon.{domain}")
                    await browser.page.goto(url)
                    await browser.page.wait_for_load_state("networkidle")

                    from extractor import AmazonProductParser
                    parser = AmazonProductParser()
                    product = await parser.parse(browser.page, asin_code, url)
                    results.append(product.to_dict())

                    click.echo(f"  - {asin_code}: {product.title[:50]}...")

                except Exception as e:
                    click.echo(f"  ✗ {asin_code}: {e}")

            # 导出结果
            if output and results:
                from storage import DataExporter
                exporter = DataExporter()
                output_path = exporter.export_products(results, output_format, output)
                click.echo(f"\nResults exported to: {output_path}")

        await shutdown_factory()

    asyncio.run(search_products())


@cli.command()
@click.pass_context
def monitor(ctx: click.Context) -> None:
    """Start the monitoring dashboard"""
    import asyncio

    from monitor import Dashboard

    cfg = ctx.obj["config"]

    if not cfg.monitor.dashboard.enabled:
        click.echo("Dashboard is disabled in configuration")
        return

    async def run_dashboard():
        dashboard = Dashboard(
            host=cfg.monitor.dashboard.host,
            port=cfg.monitor.dashboard.port,
        )
        await dashboard.start()

    click.echo(f"Starting dashboard at http://{cfg.monitor.dashboard.host}:{cfg.monitor.dashboard.port}")
    asyncio.run(run_dashboard())


@cli.command()
@click.option("--host", "-h", default="127.0.0.1", help="Bind host")
@click.option("--port", "-p", type=int, default=8080, help="Bind port")
@click.pass_context
def server(ctx: click.Context, host: str, port: int) -> None:
    """Start the API server"""
    import asyncio

    from monitor import Dashboard

    async def run_server():
        dashboard = Dashboard(host=host, port=port)
        await dashboard.start()

    click.echo(f"Starting API server at http://{host}:{port}")
    asyncio.run(run_server())


def main() -> None:
    """CLI 入口点"""
    cli(obj={})


if __name__ == "__main__":
    main()
