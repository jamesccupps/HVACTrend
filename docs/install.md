# Installation

- [Windows](#windows)
- [Linux and macOS](#linux-and-macos)
- [Run as a service](#run-as-a-service)
- [Upgrading](#upgrading)
- [Moving HVACTrend](#moving-hvactrend)
- [Uninstalling](#uninstalling)
- [Troubleshooting](#troubleshooting)

## Windows

Windows 10 and 11 are the tested platforms.

1. **Install Python 3.11 or newer** from [python.org](https://www.python.org/downloads/).
   - Tick **Add python.exe to PATH**.
   - The "python" that ships with Windows is a Microsoft Store placeholder: the installer
     skips it, and so should you.
2. **Get HVACTrend.** Either `git clone https://github.com/jamesccupps/HVACTrend.git`, or
   *Code → Download ZIP* on GitHub, then unzip.
   - Put it somewhere permanent, e.g. `C:\HVACTrend`. If it will run as a service (below), a
     folder at the root of `C:` is open to every user: the service script refuses it until
     you run it with `-LockDown` ([security.md](security.md#folder-permissions-windows)).
   - Avoid a folder that OneDrive or Dropbox syncs: the database must not be copied while
     it is being written.
3. **Double-click `install.bat`.**
   - It creates `.venv` (a private Python environment) and installs into it.
   - It then runs the setup wizard ([getting-started.md](getting-started.md#1-install-and-configure)).
   - Run it again to upgrade, or after moving the folder. With a `config\config.yaml` already
     there it keeps it and skips the wizard; `configure.bat` asks the questions again.
   - Add the AI summary's client at the same time with
     `powershell -ExecutionPolicy Bypass -File install.ps1 -WithAI`.
4. **Allow the network.**
   - The first time HVACTrend binds BACnet, Windows Firewall may ask. Allow it on the network
     your controllers are on: BACnet/IP is UDP port 47808.
   - If the web pages are shared on the network (`api.host: "0.0.0.0"`), also allow inbound
     TCP 8000 (or your `api.port`).

To run it by hand: double-click `start.bat`. It stops when you close the window.

The other steps have their own `.bat` files: `discover.bat`, `commission.bat` and
`configure.bat`. Each one uses HVACTrend's own Python whichever folder it is started from, and
keeps its window open so you can read the result.

## Linux and macOS

Linux and macOS should work (everything is plain Python), but they are not what HVACTrend is
tested on. Reports are welcome.

```bash
sudo apt install python3.11 python3.11-venv     # Debian/Ubuntu; any Python >= 3.11 will do
git clone https://github.com/jamesccupps/HVACTrend.git /opt/hvactrend
cd /opt/hvactrend
./install.sh            # or ./install.sh --ai for the AI summary
./start.sh              # run by hand; Ctrl+C stops it
```

BACnet/IP uses UDP 47808, which is not a privileged port: no root needed.

## Run as a service

The server should run from boot, and the **watchdog** must run every 5 minutes. The watchdog
is a separate program on purpose, so that a server that has stopped cannot also silence the
alert saying so. It sends every phone notification.

### Windows

Run as administrator:

```
powershell -ExecutionPolicy Bypass -File scripts\windows\install-service.ps1
```

It registers two scheduled tasks that run as SYSTEM:
- **HVACTrend Server**: at boot, and restarted within a minute if it stops.
- **HVACTrend Watchdog**: every 5 minutes.

Because they run as SYSTEM, it refuses a folder other users can change. Add `-LockDown` to
make the folder private first: SYSTEM and Administrators full control, you modify, nobody
else ([security.md](security.md#folder-permissions-windows)).

Check them in Task Scheduler. Remove both with `scripts\windows\uninstall-service.ps1`;
your data stays. Run the install script again after moving the folder.

### Linux (systemd)

Edit `User=` and the paths in `deploy/systemd/*`, then:

```bash
sudo cp deploy/systemd/hvactrend.service deploy/systemd/hvactrend-watchdog.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hvactrend.service hvactrend-watchdog.timer
journalctl -u hvactrend -f
```

## Upgrading

1. Stop HVACTrend: close `start.bat`'s window, or stop the **HVACTrend Server** task.
2. Get the new version:
   - **From a download:** unzip it, then copy everything inside its folder over your HVACTrend
     folder, replacing what is there. Your `config\config.yaml`, `config\secrets.env` and
     `data\` are not in the download, so they stay as they are.
   - **From git:** `git pull`.
3. Double-click `install.bat` (Linux/macOS: `./install.sh`). It picks up new dependencies and
   keeps your settings.
4. Start it again: `start.bat`, or start the **HVACTrend Server** task.

The database upgrades itself on start. New settings take their defaults;
`config/config.example.yaml` shows them.

## From your phone, anywhere (Tailscale)

[Tailscale](https://tailscale.com) joins your own devices into a private network, so your phone
can reach HVACTrend from anywhere without opening anything to the internet.

1. Install Tailscale on the HVACTrend computer and on your phone, signed in to the same
   account. Turn on MagicDNS and HTTPS certificates in the Tailscale admin console (DNS page).
2. On the HVACTrend computer, put its Tailscale name (`<computer>.<tailnet>.ts.net`) in
   `api.allowed_hosts`.
3. Give it an HTTPS address. On that computer:
   ```
   tailscale serve --bg 8000
   ```
   The pages are then at `https://<computer>.<tailnet>.ts.net`, with a real certificate, from
   any of your devices. It lasts across restarts; `tailscale serve reset` undoes it.
4. If every device on your tailnet is yours, add its networks to `api.local_hosts`, so your
   phone gets every page and not only the trend viewer and Realtime:
   ```yaml
   local_hosts: ["100.64.0.0/10", "fd7a:115c:a1e0::/48"]
   ```
   Then restart HVACTrend.

Never use **Tailscale Funnel** for this: it puts the pages on the public internet.

## Moving HVACTrend

**To another folder on the same computer:**
1. Stop HVACTrend, then move the folder.
2. Double-click `install.bat` in the new place, once. It updates the install for the new
   folder and keeps your settings and data. It needs the internet.
3. If HVACTrend runs as a service, run `scripts\windows\install-service.ps1` again, as
   administrator. Its tasks still start the copy in the old folder until you do.

Until step 2, `start.bat` and the other launchers say the folder was moved, and stop.

**To another computer:** stop the server, then copy these to the new installation:
- `config/config.yaml`;
- `config/secrets.env`;
- `data/hvactrend.db`.

Or restore the newest backup from `data/backups` instead of the database. Then:
- update `bacnet.local_address` to the new computer's address;
- run `install.bat` there (it keeps an existing config).

## Uninstalling

Remove the service (above) if you installed it, then delete the folder. HVACTrend writes
nothing outside it, except the off-site backup folder if you set one.

## Troubleshooting

**Nothing answers `discover.py`.**
- **Address:** check `bacnet.local_address` is this computer's address on the controls
  network (`ipconfig`), with the right prefix.
- **Firewall:** UDP 47808 must be allowed inbound.
- **Port in use:**
  - The HVACTrend server must not be running; only one program can use the BACnet port.
  - The same goes for other BACnet software on this computer (a workstation, a BACnet
    explorer).
- **A controller on another subnet:** try `--directed 192.0.2.10` to ask it directly.
  Broadcasts do not cross routers unless a BBMD forwards them.

**"bacnet.local_address is still a placeholder".** `config.yaml` still has `<COLLECTOR_IP>` or
`<LOGGER_DEVICE_INSTANCE>`. Run the wizard: double-click `configure.bat`.

**A window flashes and closes.** A `.py` file in `scripts\` was double-clicked. Windows runs it
with its own Python, which doesn't have HVACTrend's packages, and the window closes before you
can read the error.
- Double-click the `.bat` file in the HVACTrend folder instead: `discover.bat`,
  `commission.bat`, `configure.bat` or `start.bat`.
- Or open a Command Prompt in the HVACTrend folder and type the command with HVACTrend's own
  Python: `.venv\Scripts\python scripts\discover.py --identify`.

**"This HVACTrend folder was moved after it was installed", or Python warns that a folder
"does not exist; skipping sys.path append".** The folder was moved after `install.bat` ran,
and its private environment still points at the old place. Double-click `install.bat` once in
the new place, then rerun the service script if you use it
([Moving HVACTrend](#moving-hvactrend)).

**The pages open but nothing is logged.**
- Point Selection: are any points ticked?
- The banner at the top and `logs/hvactrend.log` say whether BACnet bound.
- `/health` should show `"collector_running": true`.

**Readings stop for one controller.** The watchdog alerts you after 30 minutes. Check the
controller and its network. The Point Coverage page and the per-controller poll health show
what is failing.

**The browser shows an old page after an upgrade.** Hard-refresh (Ctrl+F5).

**Where are the logs?** `logs/hvactrend.log`, rotated at 5 MB. The watchdog prints only when
something is wrong; under Task Scheduler see its *Last Run Result*.
