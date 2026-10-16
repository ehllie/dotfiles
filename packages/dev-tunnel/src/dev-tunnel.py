# pyright: reportCallInDefaultInitializer=false
import os
import subprocess
import tempfile
from pathlib import Path
from signal import SIGINT

import typer
import yaml

app = typer.Typer(add_completion=False, name="dev_tunnel")

DEFAULT_CREDS_DIR = Path.home() / ".cloudflared"
CLOUDFLARED_CONFIG = DEFAULT_CREDS_DIR / "config.yml"


def resolve_credentials_dir() -> Path:
    if CLOUDFLARED_CONFIG.exists():
        with CLOUDFLARED_CONFIG.open() as f:
            cfg = yaml.safe_load(f) or {}
        creds_file = cfg.get("credentials-file")
        if creds_file:
            return Path(creds_file).expanduser().parent
    return DEFAULT_CREDS_DIR


def resolve_tunnel_uuid(creds_dir: Path, flag_value: str | None) -> str:
    if flag_value:
        return flag_value
    env = os.environ.get("TUNNEL_UUID")
    if env:
        return env
    creds = sorted(p for p in creds_dir.glob("*.json") if p.stem != "cert")
    if len(creds) == 1:
        return creds[0].stem
    if not creds:
        raise typer.BadParameter(f"No credential files found in {creds_dir}")
    listing = "\n".join(f"  {p.stem}" for p in creds)
    raise typer.BadParameter(
        f"Multiple tunnels found in {creds_dir}; specify --tunnel-uuid or TUNNEL_UUID:\n{listing}"
    )


@app.command()
def main(
    port: int = typer.Argument(..., help="Local port to tunnel to"),
    hostname: str | None = typer.Option(
        None,
        "--hostname",
        "-h",
        envvar="DEV_TUNNEL_HOSTNAME",
        help="Public hostname (or set DEV_TUNNEL_HOSTNAME)",
    ),
    tunnel_uuid: str | None = typer.Option(
        None,
        "--tunnel-uuid",
        "-t",
        envvar="TUNNEL_UUID",
        help="Tunnel UUID (auto-detected if exactly one credential is present)",
    ),
):
    if not hostname:
        raise typer.BadParameter("--hostname is required (or set DEV_TUNNEL_HOSTNAME)")

    creds_dir = resolve_credentials_dir()
    uuid = resolve_tunnel_uuid(creds_dir, tunnel_uuid)
    credentials_file = creds_dir / f"{uuid}.json"

    if not credentials_file.exists():
        raise typer.BadParameter(f"Credentials file not found: {credentials_file}")

    with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
        config = {
            "tunnel": uuid,
            "credentials-file": str(credentials_file),
            "ingress": [
                {"hostname": hostname, "service": f"http://127.0.0.1:{port}"},
                {"service": "http_status:404"},
            ],
        }
        yaml.dump(config, f)
        config_file = f.name

    process = subprocess.Popen(
        ["cloudflared", "--config", config_file, "--no-autoupdate", "tunnel", "run"],
        text=True,
    )

    try:
        process.communicate()
    except KeyboardInterrupt:
        typer.echo("Received keyboard interrupt, exiting...")
    finally:
        process.send_signal(sig=SIGINT)
        process.wait()
        os.remove(config_file)


if __name__ == "__main__":
    app()
