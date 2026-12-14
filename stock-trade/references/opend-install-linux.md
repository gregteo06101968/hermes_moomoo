# Installing Moomoo OpenD + SDK on Ubuntu/Linux

OpenD is the gateway every moomoo SDK/terminal call goes through (127.0.0.1:11111). It needs Greg's interactive login and trade unlock, so Hermes installs it but never logs in or unlocks.

1. Download the official tarball (needs a browser User-Agent, ~450 MB):
   `curl -sL -A "Mozilla/5.0 (X11; Linux x86_64) Chrome/126.0" -o MoomooOpenD.tar.gz "https://www.moomoo.com/download/fetch-lasted-link?name=opend-ubuntu"` then `tar --no-same-owner -xzf` into `~/moomoo-opend/`. Other platforms: `name=opend-windows|opend-macos|opend-centos`.
2. The archive holds two flavours: `moomoo_OpenD-GUI_<ver>_Ubuntu*/` (AppImage; prefer it on a desktop — login and the trade Unlock button live in its window; `chmod +x` the AppImage) and `moomoo_OpenD_<ver>_Ubuntu*/` (command-line `./OpenD`, configured in `OpenD.xml`). Check `echo $DISPLAY` and `ls /tmp/.X11-unix` first: on a headless host the GUI cannot start, so use the command-line build (operation notes in `linux-cli-opend.md`).
3. SDK: `python3 -m venv ~/moomoo-opend/.venv && ~/moomoo-opend/.venv/bin/pip install moomoo-api`; verify with `python -c "import moomoo"`. Use that venv python for every SDK script.
4. Verify without logging in: `ldd OpenD | grep 'not found'` must be empty. Nothing listens on port 11111 until Greg starts OpenD and logs in.
5. Terminal broker: see `local-terminal.md`.

Skills written on Windows reference `D:\hermes\...` and `moomoo_OpenD.exe`; translate to the Linux paths above rather than assuming those exist.
