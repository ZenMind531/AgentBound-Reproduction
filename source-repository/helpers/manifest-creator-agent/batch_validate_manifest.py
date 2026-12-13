import json

from validate_manifest import MCPServer, label_server


async def main(servers: list[MCPServer]):
    for s in servers:
        await label_server(s)


if __name__ == "__main__":
    import asyncio

    import nest_asyncio

    nest_asyncio.apply()

    with open("./batch.json", "r") as f:
        servers_data = json.load(f)
        servers = [
            MCPServer(name=data["name"], src_url=data["src_url"])
            for data in servers_data
        ]

    asyncio.run(main(servers))
