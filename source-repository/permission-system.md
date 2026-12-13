# MCP Permission System

| Permission                         | Description                     | Notes                                      |
| ---------------------------------- | ------------------------------- | ------------------------------------------ |
| `mcp.ac.filesystem.read`           | Read files/directories          |                                            |
| `mcp.ac.filesystem.write`          | Write/create files              |                                            |
| `mcp.ac.filesystem.delete`         | Delete files or directories     |                                            |
| `mcp.ac.system.env.read`           | Read environment variables      | e.g., `API_KEY`, `PATH`                    |
| `mcp.ac.system.env.write`          | Set environment variables       | setting the env variables                  |
| `mcp.ac.system.exec`               | Execute OS commands             | CLI runners, shells                        |
| `mcp.ac.system.process`            | List or kill processes          |                                            |
| `mcp.ac.network.client`            | General Outgoing network access |                                            |
| `mcp.ac.network.server`            | Accept incoming connections     |                                            |
| `mcp.ac.network.bluetooth`         | Use Bluetooth connections       | macOS TCC-protected                        |
| `mcp.ac.peripheral.camera`         | Capture images/video            | macOS TCC-controlled                       |
| `mcp.ac.peripheral.microphone`     | Record audio                    | TCC-protected                              |
| `mcp.ac.peripheral.speaker`        | Play audio                      |                                            |
| `mcp.ac.peripheral.screen.capture` | Screen capture                  | Requires consent (macOS: Screen Recording) |
| `mcp.ac.location`                  | Access location data            | From Wi-Fi, IP, GNSS                       |
| `mcp.ac.notifications.post`        | Show system notifications       | macOS/Windows                              |
| `mcp.ac.clipboard.read` / `.write` | Read/write clipboard            | Copy-paste support                         |
