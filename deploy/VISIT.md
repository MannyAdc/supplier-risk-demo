# When a visitor wants to try the demo

**Every visit gets a new access code.** Set it before you start the server, because the server reads the code only when it starts. The code is a guest password: it lets someone ask questions, and nothing else.

Follow these steps from top to bottom. If Claude helps you, say "a visitor wants to try the demo", and Claude goes through them with you.

1. **Check that the live version still exists.** Do step 30 of `OWNER_STEPS.md` with the commit in `/proc-risk-assess/image-tag`. AWS keeps only the 5 newest server images, and every merge on GitHub adds one. Claude can count the newer images from the runs on GitHub first, but that is a guess, not a check. If the live one is gone, release a newer one first (`OWNER_STEPS.md`, steps 28 to 31). Then open **"Billing and Cost Management"** (from memory) and look at this month's cost, or send Claude a screenshot. Over USD 12, AWS may stop the server by itself, or no longer protect it, so only the 4-hour stop is sure.
2. **Make a new code.** In the project folder, run the command below and copy what it prints.

```powershell
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(24))"
```

3. **Save the new code in AWS.** Open **"Systems Manager"**, then **"Parameter Store"**, open `/proc-risk-assess/access-code`, press **"Edit"** (from memory), replace the value and press **"Save changes"** (from memory).
4. **Start the server.** Open **"EC2"**, then **"Instances"**, tick the server, then **"Instance state"**, **"Start instance"** (from memory). It is ready after about 2 minutes.
5. **Send the visitor the page's address and the code,** privately. Never put the code in a GitHub issue, a file or a chat with Claude.
6. **After the visit, stop the server:** **"Instance state"**, **"Stop instance"** (from memory). It also stops by itself after 4 hours.

**The costs are limited.** Questions stop after USD 1 for each start, and after USD 3 in a month. The restart of the start script in `OWNER_STEPS.md` ("If the page does not come up") also begins a new USD 1 period. A restart of the API container alone keeps it. The USD 3 a month still holds.
