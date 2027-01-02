import click
import secrets

from app.extensions import db
from app.modules.api import api_bp
from app.modules.api.models import ApiKey
from app.modules.api.services import hash_key

@api_bp.cli.command("create-key")
@click.option("--name", prompt="Tên cửa hàng")
def create_key(name):
    """Cấp apikey cho cửa hàng."""
    name = name.strip()
    if not name:
        raise click.ClickException("Tên không được để trống")
    same = db.session.scalar(db.select(ApiKey).where(ApiKey.name == name))
    if same:
        raise click.ClickException("Cửa hàng đã có key.")

    raw_key = "kho_" + secrets.token_hex(16)
    db.session.add(ApiKey(name=name, key_hash=hash_key(raw_key)))
    db.session.commit()
    click.echo(f"Key là: {raw_key}")