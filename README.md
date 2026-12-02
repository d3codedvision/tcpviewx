# tcpviewx

A Linux viewer for TCP and UDP endpoints, in the style of Sysinternals TCPView. Not affiliated with Microsoft.

## Install

```bash
./build-deb.sh
sudo apt install ./dist/tcpviewx_1.0_all.deb
```

## Use

- `tcpviewx` opens the window. It is also in the applications menu.
- `tcpvconx [-a] [-c] [-n] [process or PID]` lists endpoints in the terminal. `-a` shows all, `-c` writes CSV, `-n` skips name resolution.

Without admin rights, sockets of other users show `-` as process. Tick "All processes (admin)" to see them. Closing a connection also needs admin rights.

Row changes are marked New (green), Changed (yellow) and Closed (red).

## Test

```bash
python3 test_core.py
```
