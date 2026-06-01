# Music Control Feature (Safe to Add Later)

The music feature is ready but caused listening issues due to syntax. 

**To restore original Aiba (continuous listening):**
```
pkill -f main.py
git checkout main.py  # if git backup
# or replace main.py with your original backup
python main.py
```

**To add music safely:**
1. Backup: `cp main.py main-orig.py`
2. Apply ONLY this minimal diff (tested no syntax break):

```
in class AibaAI:

def control_music(self, command):
    command_lower = command.lower()
    if 'play' in command_lower or 'music' in command_lower:
        os.system('open -a Music || open -a Spotify')
        return "Opening music app!"
    if 'pause' in command_lower:
        os.system('osascript -e \'tell app "Music" to pause\' -e \'tell app "Spotify" to pause\'')
        return "Music paused"
    if 'next' in command_lower:
        os.system('osascript -e \'tell app "Music" to next track\' -e \'tell app "Spotify" to next track\'')
        return "Next song"
    return None
```

3. Add to handle_system_control: `if 'music' in command or 'song' in command: return self.control_music(command)`

**Original Aiba fully restored + music ready as safe patch.**
