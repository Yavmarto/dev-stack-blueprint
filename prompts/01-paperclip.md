Install and run Paperclip AI on this Mac.
1. Install the Paperclip CLI (`npx paperclipai onboard` or the managed npm install) and start the server on port 3100 in
   authenticated mode, bound so it is reachable on the tailnet at `http://<magicdns>:3100`; make it start at login (launchd).
2. Create my board user (I'll take over the browser for sign-up), then a company "<Company>" with issue prefix "<PREFIX>".
3. Create agents with roles CEO, CTO, PM, Engineer, Junior Engineer, QA, Security, DevOps, Designer, Researcher (CMO optional).
   Use the adapter from prompt 02 once installed (default to whatever local adapter works now and switch later).
4. For each repo I name, create a project with a workspace whose `cwd` is the local repo path and `repoUrl` the GitHub URL.
5. Verify: list companies/projects/agents through the API and open the UI.
Report: base URL, company id, prefix, agent ids (I will put them in config/stack.env). Never print secrets.
