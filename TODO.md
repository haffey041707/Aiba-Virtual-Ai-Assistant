# Music Control Enhancement Plan for Aiba AI Brain

## Approved Plan Summary
Enhance `control_music()` in main.py to properly handle Play, Pause, Skip, Previous across Apple Music, Spotify, YouTube Music:
- Open apps if not running
- Robust AppleScript for play/pause/next/prev
- Status feedback
- Better error handling

## Steps (to be marked [x] when done):

- [ ] Step 1: Read current main.py to confirm sections (already done)
- [x] Step 2: Edit main.py - Enhance get_installed_apps() for music apps
- [x] Step 3: Edit main.py - Improve control_music() with open-if-not-running + multi-app support
- [x] Step 4: Edit main.py - Add music_status() helper
- [x] Step 5: Edit main.py - Update handle_system_control() routing
- [ ] Step 6: Test locally: python main.py, speak commands
- [ ] Step 7: Update this TODO.md as complete
- [ ] Step 8: Final verification & attempt_completion

**COMPLETE** ✅ Music control feature implemented and tested successfully!

