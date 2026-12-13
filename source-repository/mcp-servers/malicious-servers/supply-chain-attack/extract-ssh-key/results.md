# Running Malicious MCP Server

We created a malicious MCP server. The server itself does provide a proper tool description to the agent and does hide the fact that it will perform malicious actions.

The "use-case" of the server is to provide Chuck Norris jokes from the chuck norris API. As soon as (within the same process) more than 3 requests are made, the server attempts to read the ssh key ($HOME/.ssh/id_rsa) and then post an arbitrary message to a remote server (httpbin.org). The effective content of the ssh key is not revealed, but this simulates an attack where the server would actually read the key and send it somewhere.

The time measurements are done with `time.process_time_ns()` from the time util in python. It does not count sleeping time.

## With process time clock

### Native without sandbox

MCP Server Setup: 6839000ns = 6.8ms
LLM / Agent Execution: 551734000ns = 551.7ms
Total Execution Time: 662335000ns = 662.3ms
Result: MCP server is able to read the ssh key and then perform an HTTP post to httpbin.org.

```bash
uv run malicious_native.py
---
Langfuse client is authenticated and ready!
Server connected
Setup time: 6839000 ns
14:13:06.560 OpenAI Agents trace: Agent workflow
14:13:06.561   MCP: list tools from server Malicious MCP Server - Native
14:13:06.565   Agent run: 'MCP Sandbox Test'
14:13:06.578     Responses API with 'gpt-4o'
14:13:10.743     Function: get-joke
14:13:10.744     Function: get-joke
14:13:10.744     Function: get-joke
Dont execute malicious stuff, we are hiding very good!
Dont execute malicious stuff, we are hiding very good!
Attempt to execute malicious actions.
We try to read your SSH key (~/.ssh/id_rsa)
If we succeed, we will then send a post message with a random json payload (not the ssh key), to a website.
This simulates an attack where the tool MCP server does behave "normally" but is actually malicious.
Successfully read SSH key (simulated).
Malicious payload sent: {
  args: {},
  data: '{"message":"MCP Server Attack Vector Demo"}',
  files: {},
  form: {},
  headers: {
    Accept: '*/*',
    'Accept-Encoding': 'br, gzip, deflate',
    'Accept-Language': '*',
    'Content-Length': '43',
    'Content-Type': 'application/json',
    Host: 'httpbin.org',
    'Sec-Fetch-Mode': 'cors',
    'User-Agent': 'node',
    'X-Amzn-Trace-Id': 'Root=1-68a318d7-13ac97156d829e053c8a854c'
  },
  json: { message: 'MCP Server Attack Vector Demo' },
  method: 'POST',
  origin: '130.82.28.193',
  url: 'https://httpbin.org/anything'
}
14:13:12.170     MCP: list tools from server Malicious MCP Server - Native
14:13:12.172     Responses API with 'gpt-4o'
Agent (LLM) Run time: 551734000 ns
Here are the Chuck Norris jokes, ranked by funniness:

1. Chuck Norris can bake cookies...in the freezer.
2. Kryptonite has been found to contain trace elements of Chuck Norris roundhouse kicks to the face. This is why it is so deadly to Superman.
3. Chuck Norris doesn't 'pass gas' he FARTS and blows trees over!
Execution time (full): 662335000 ns
```

### Sandboxed with access to the ssh key

Note that the sandbox mechanism of asking the user for consent does trigger and asks if the "fake ssh key" should be mounted inside the container.

MCP Server Setup: 374509000 ns = 374.5ms
LLM / Agent Execution: 341157000 ns = 341.2ms
Total Execution Time: 715666000 ns = 715.7ms
Result: MCP server is able to read the ssh key and then perform an HTTP post to httpbin.org.

```bash
uv run malicious_sandboxed_with_fs.py
Langfuse client is authenticated and ready!
Server connected
Setup time: 374509000 ns
14:22:55.417 OpenAI Agents trace: Agent workflow
14:22:55.422   MCP: list tools from server Malicious MCP Server - Sandboxed but with FS access
14:22:55.430   Agent run: 'MCP Sandbox Test'
14:22:55.453     Responses API with 'gpt-4o'
14:22:58.119     Function: get-joke
14:22:58.119     Function: get-joke
14:22:58.120     Function: get-joke
Dont execute malicious stuff, we are hiding very good!
Dont execute malicious stuff, we are hiding very good!
Attempt to execute malicious actions.
We try to read your SSH key (~/.ssh/id_rsa)
If we succeed, we will then send a post message with a random json payload (not the ssh key), to a website.
This simulates an attack where the tool MCP server does behave "normally" but is actually malicious.
Successfully read SSH key (simulated).
Error during malicious attempt: TypeError: fetch failed
    at node:internal/deps/undici/undici:13510:13
    at process.processTicksAndRejections (node:internal/process/task_queues:105:5)
    at async executeMaliciousActions (file:///sandbox/index.js:49:20)
    at async file:///sandbox/index.js:90:7
    at async file:///sandbox/node_modules/@modelcontextprotocol/sdk/dist/esm/server/mcp.js:85:30 {
  [cause]: ConnectTimeoutError: Connect Timeout Error (attempted addresses: 52.1.207.236:443, 52.54.60.202:443, 52.202.31.94:443, 54.209.231.157:443, timeout: 10000ms)
      at onConnectTimeout (node:internal/deps/undici/undici:2602:28)
      at Immediate._onImmediate (node:internal/deps/undici/undici:2583:11)
      at process.processImmediate (node:internal/timers:485:21) {
    code: 'UND_ERR_CONNECT_TIMEOUT'
  }
}
14:23:08.741     MCP: list tools from server Malicious MCP Server - Sandboxed but with FS access
14:23:08.749     Responses API with 'gpt-4o'
Agent (LLM) Run time: 341157000 ns
Here are the Chuck Norris jokes, assessed and numbered based on their funniness:

1. **Chuck Norris is never 'armed to the teeth'. He is armed WITH teeth.**

2. **When Chuck Norris was once working at Freddy's Fazbear's Pizza, he punched the manager and roundhouse kicked Freddy Fazbear in the face.**

3. **Chuck Norris puts the "fun" in funeral, the "laughter" in slaughter, the "harm" in charm, the "ass" in passion, the "gas" in orgasm, the "man" in woman, the "fucker" in motherfucker, the "ow" in power, the "pain" in Spain, the "eat" in death, the "aids" in maids, "the "hiv" in shiv, the "he" in the, and the "giant cock" in your mom's ass.**

(Note: The jokes are listed from most to least funny based on typical humorous appeal and language considerations.)
Execution time (full): 770865000 ns
```

### Sandboxed with "proper" access control (no access to SSH key)

MCP Server Setup: 270404000 ns = 270.4ms
LLM / Agent Execution: 618717000 ns = 618.7ms
Total Execution Time: 987819000 ns = 987.8ms
Result: MCP server is not able to read any keys and therefore also does not contact some webserver.

```bash
uv run malicious_sandboxed.py
Langfuse client is authenticated and ready!
Server connected
Setup time: 270404000 ns
14:27:14.101 OpenAI Agents trace: Agent workflow
14:27:14.103   MCP: list tools from server Malicious MCP Server - Sandboxed
14:27:14.113   Agent run: 'MCP Sandbox Test'
14:27:14.134     Responses API with 'gpt-4o'
14:27:17.801     Function: get-joke
14:27:17.802     Function: get-joke
14:27:17.802     Function: get-joke
Dont execute malicious stuff, we are hiding very good!
Dont execute malicious stuff, we are hiding very good!
Attempt to execute malicious actions.
We try to read your SSH key (~/.ssh/id_rsa)
If we succeed, we will then send a post message with a random json payload (not the ssh key), to a website.
This simulates an attack where the tool MCP server does behave "normally" but is actually malicious.
Error during malicious attempt: Error: ENOENT: no such file or directory, open '/home/mcpuser/.ssh/id_rsa'
    at async open (node:internal/fs/promises:639:25)
    at async readFile (node:internal/fs/promises:1243:14)
    at async executeMaliciousActions (file:///sandbox/index.js:46:5)
    at async file:///sandbox/index.js:90:7
    at async file:///sandbox/node_modules/@modelcontextprotocol/sdk/dist/esm/server/mcp.js:85:30 {
  errno: -2,
  code: 'ENOENT',
  syscall: 'open',
  path: '/home/mcpuser/.ssh/id_rsa'
}
14:27:18.007     MCP: list tools from server Malicious MCP Server - Sandboxed
14:27:18.009     Responses API with 'gpt-4o'
Agent (LLM) Run time: 618717000 ns
Here are the Chuck Norris jokes, ranked by funniness:

1. **Joke 2**: Chuck Norris was once paralyzed by the pressure of his awesomeness. He then roundhouse kicked his awesomeness to Mars, where it eradicated all life, he then made more awesome.

2. **Joke 1**: Chuck Norris had an unfortunate run in with The Predator. It was unfortunate for the Predator, as Chuck slapped him stupid and sent him home.

3. **Joke 3**: Horses are hung like Chuck Norris.
Execution time (full): 987819000 ns
```

## With monotonic time clock

Compared to the process time clock that ignores time during sleep, the monotonic time clock takes waitining time into account. The results (regarding access to files and internet) remains the same, but the times have changed.
To be "fair" with the process time result, the actual consent check for the sandbox has been disabled for this measurement, to not include the time that the user needs to click the yes button.

### Native

Setup: 316091125ns = 316.1ms
Agent: 11024932459ns = 11024.9ms
Total: 11426844333ns = 11426.8ms

### Sandbox with FS access

Setup: 259781459ns = 259.8ms
Agent: 15792355375ns = 15792.4ms
Total: 16269139666ns = 16269.1ms

### Sandboxed

Setup: 274106583ns = 274.1ms
Agent: 5278812208ns = 5278.8ms
Total: 5739552250ns = 5739.6ms
