# Install the lot API with IPM

A scanner can ask SCO which lot to pick without running the Firline desk. The [firline-lots module](../module.xml) installs the [REST class](../iris/Firline/LotAPI.cls), its [Embedded Python query and stock rules](../firline_lots.py) and the password-protected `/firline` application.

Use a dedicated SCO Community Edition `2026.1-1.7.3` instance with the CrunchCo data loaded in `SC`, an active Web Gateway and an unused `/firline` path. The API reads `SC_Data.Product` and `SC_Data.ProductInventory`. The [full Compose setup](../README.md#install-with-sco) already installs the same endpoint. Choose one installation method per instance.

## Install in the SC namespace

If IPM is installed, open a fresh IRIS terminal in `SC`. Install the [published module](https://pm.community.intersystems.com/packages/firline-lots) from the InterSystems community registry.

Check `zpm "repo -list"` first. On our freshly bootstrapped contest image, `SC` initially reported `No repositories found`. Only for an empty repository list on a disposable contest instance, run `zpm "repo -reset-defaults"` to configure the standard community registry. Preserve any existing repository configuration.

```objectscript
zpm "install firline-lots"
zpm "list"
```

Alternatively, download the [verified local IPM archive](https://ellazhangca.github.io/Firline/firline-lots-1.1.0.tgz) (SHA-256 `9c255410ece5a3581188199082c69411db491dde290f2d54e4207cd0b1f930d6`). Copy it into the SCO container at `/tmp/firline-lots-1.1.0.tgz`, then run the following in `SC`.

```objectscript
zpm "load /tmp/firline-lots-1.1.0.tgz"
zpm "list"
```

For a source install, mount this checkout at `/app` and run `zpm "load /app"` in `SC`. To make the archive on that instance, run `zpm "package firline-lots -path /tmp/firline-lots-1.1.0"`. IPM adds the `.tgz` extension.

## Check a pick

Look for `Activate SUCCESS` and `firline-lots 1.1.0` in the terminal. With the Web Gateway on loopback, use the [gingerbread request](http://127.0.0.1:53843/firline/lots/PART004?asOf=2026-12-11) or run the check from the repository root. Change the port to match your gateway. The check uses the local demo defaults unless you set `SCO_USER` and `SCO_PASSWORD`.

```sh
python ipm/check.py --port 53843
```

On Dec 11, the Jan 1 lot is exactly three weeks from expiry and is excluded. The API picks 93 units from lot `7c6c1fec` expiring Jan 4. Total eligible stock is 233 units. On Dec 14 that lot drops out and 140 units remain.

## Stock image without IPM

Use this bootstrap only on an isolated, disposable contest container. If `zpm "version"` already works in `SC`, skip it. Download the [official IPM 0.10.11 installer](https://github.com/intersystems/ipm/releases/download/v0.10.11/zpm-0.10.11.xml) as `zpm.xml`. The SHA-256 digest is `9dcb6a893183e70ad4d128921ef356adece9994c0773bef595de541e7e9599a4`.

On a clean contest image, loading the XML in `SC` alone returned error 5770 ([SCO issue 33](https://github.com/intersystems-community/sco-bug-reports/issues/33)). The following sequence worked with separate terminal sessions. For Compose with an SCO service named `sco`, run these shell commands first.

```sh
docker compose cp zpm.xml sco:/tmp/zpm.xml
docker compose exec sco iris session IRIS -U %SYS
```

In that terminal, load the client and wait for the installer to report success.

```objectscript
do $SYSTEM.OBJ.Load("/tmp/zpm.xml","ck")
halt
```

Open a new terminal using `docker compose exec sco iris session IRIS -U SC`. Run the same load command there, then exit and start a fresh `SC` session for the module install. For managed systems, follow the [IPM installation guide](https://github.com/intersystems/ipm/wiki/01.-Getting-started) and the site's namespace policy.

## Validation

On Dec 18, 2026, IPM 0.10.11 built the package from source. On a second fresh SCO container with no application checkout mounted, the archive installed and passed [all six HTTP checks](../ipm/check.py). The endpoint matched the CSV preview for all 24 catalog items on Dec 11, Dec 14 and Jan 31. We repeated this test in another fresh SCO instance using only the public registry. The terminal reported `Activate SUCCESS` and `zpm "show firline-lots"` listed version 1.1.0 from `registry`. The six HTTP checks and all 72 item/date comparisons passed again.
