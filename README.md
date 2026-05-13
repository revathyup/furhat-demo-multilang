# furhat-demo-multilang
 What this does

- Furhat attends user A
- User A speaks in language A (typed mode or live mic mode)
- Script translates to language B and Furhat speaks to user B
- Furhat attends user B
- User B replies in language B (typed mode or live mic mode)
- Script translates back to language A and Furhat speaks to user A

This keeps the demo reliable and fast to run.
## After you clone

1. **Open a terminal in the project folder**

   ```powershell
   cd furhat-demo-multilang
   ```

2. **Python 3.10+** — use a venv if you like:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install one dependency**

   ```powershell
   pip install websocket-client
   ```

4. **Set your OpenAI key** (needed for real translation)

   ```powershell
   $env:OPENAI_API_KEY = "sk-..."
   ```

   Or set it once in Windows and open a new terminal.

5. **Run** — put your Furhat’s IP instead of the example:

   ```powershell
   python furhat_bilingual_demo.py --robot-ip 192.168.1.108
   ```

   Optional: `--lang-a en --lang-b es` (defaults are `en` and `es`).  
   Optional: `--api-key YOUR_FURHAT_KEY` if your robot needs WebSocket auth.  
   Optional: `--input-mode typed` to type what was said instead of Furhat listen.  
   Optional: `--translator mock` to skip OpenAI (still needs the robot for gaze/speech).

That’s it.
