"""Local, character-scoped reward picker. No store API, account identifiers or receipts."""
import csv
from functools import lru_cache
import hmac
import os
from pathlib import Path
import re
import secrets
import time

from flask import Blueprint, abort, redirect, render_template, request, url_for

from .catalog import DB_DIR, reset_due, shop
from . import budget
from .logic import GUILD_MAIL_TYPES, buy_shop_item_response
from player_db import db
from scripts.local_offers import offer_labels

local = Blueprint("grants", __name__, template_folder="templates")
_key = secrets.token_bytes(32)


@lru_cache(maxsize=1)
def names():
    with Path(DB_DIR, "SystemData_Localize_EN.csv").open(encoding="utf-8-sig", newline="") as fp:
        return {r["Keyword"]: r["Name"] for r in csv.DictReader(fp) if r.get("Name")}


@lru_cache(maxsize=1)
def product_names():
    return {key: name for key, (name, _) in offer_labels().items()}


@lru_cache(maxsize=1)
def item_names():
    # A level or cosmetic variant often shares its parent's localization key.
    labels = names()
    with Path(DB_DIR, "SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
        return {r["Index"]: labels.get(r["Localize"], r["Name"]) for r in csv.DictReader(f)}


def describe_item(index):
    return f"{item_names().get(str(index), 'Item')} (#{index})"


@lru_cache(maxsize=1)
def packages():
    groups = {}
    with Path(DB_DIR, "SystemData_Package.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            kind = row["RewardType"]
            if kind == "Item":
                kind = describe_item(row["ItemIndex"])
            level = int(row["LevelUp"])
            suffix = f" at level {level}" if level else ""
            text = f"{int(row['RewardAmount']):,} × {kind}{suffix}"
            groups.setdefault(int(row["Index"]), []).append(text)
    return groups


def details(row):
    if row["reward_type"] == "Package":
        lines = packages().get(row["index"], []).copy()
        if row["index"] in GUILD_MAIL_TYPES:
            from QuestsHandlers.encounters import solo
            lines[1] += " by mail to your inbox" if solo() else " by mail for you and each guild member"
    else:
        kind = row["reward_type"]
        if kind == "Item":
            kind = describe_item(row["reward_index"])
        lines = [f"{row['reward_amount']:,} × {kind}"]
    if row["index"] == 125101:
        lines.append("2 × Expansion Key")
    if row["daily_reward_amount"]:
        extras = {125100: "", 125101: ", 2 keys and 10 lesser ambers", 125102: ", 600 bone shards and 100,000 gold"}
        lines.append(f"{row['daily_reward_amount']} gems{extras[row['index']]} per sign-in day for the next 29 days")
    if row["mileage_bonus"]:
        lines.append(f"{row['mileage_bonus']:,} mileage")
    return lines


def token(sn, index, meta, player):
    # Bind to the saved count and timestamp. Re-submitting a form after success
    # must never duplicate a grant, even when a product has no purchase limit.
    # An old form must not become valid when a period reset drops the counter.
    day = int(time.time()) // 86400
    # An open testing form must not consume the daily allowance after a
    # settings change. Include the mode even on saves without a revision.
    revision = player.get("journey", {}).get("revision", 0)
    unlimited = int(budget.balance(player).get("unlimited", False))
    content = f"{sn}/{index}/{day}/{revision}/{unlimited}/{meta.get('count',0)}/{meta.get('last_buy',0)}"
    return hmac.digest(_key, content.encode(), "sha256").hex()


@local.after_request
def private(response):
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                             "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                             "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"})
    return response


@local.get("/local-budget")
def solo_budget():
    # The Mac viewer runs inside the edition's private loopback network.
    if (os.environ.get("IRE_EDITION_SOLO") != "1" or os.environ.get("IRE_SOLO") != "1"
            or request.remote_addr != "127.0.0.1"
            or not re.fullmatch(r"127\.0\.0\.1(:\d+)?", request.host)):
        abort(404)
    with db.lock:
        db._maybe_reload()
        created = [p for p in db.data["players"].values() if int(p.get("character_sn", 0)) > 0]
        if len(created) != 1:
            return "", 204
        return budget.balance(created[0])


@local.route("/local-shop", methods=["GET", "POST"])
def page():
    if os.environ.get("IRE_LOCAL_SHOP", "1") != "1" or not re.fullmatch(
            r"(localhost|127\.0\.0\.1)(:\d+)?", request.host):
        abort(404)
    if request.method == "POST" and request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/"):
        abort(403)
    with db.packet():
        characters = {int(p["character_sn"]): (uid, p["character_name"])
                      for uid, p in db.data["players"].items() if p.get("character_sn")}
        params = request.form if request.method == "POST" else request.args
        sn = params.get("character", type=int)
        query = params.get("find", "").strip()[:100]
        if request.method == "POST":
            index = request.form.get("product", type=int)
            row = shop.get(index) if index else None
            if sn not in characters or not row or row["currency"] != "pay":
                abort(400)
            uid = characters[sn][0]
            meta = db.get_shop_purchases(uid).get(str(index), {})
            supplied = request.form.get("token", "").encode()
            if not hmac.compare_digest(supplied, token(sn, index, meta, db.get_player(uid)).encode()):
                abort(409, "This form has expired. Reload the local shop to try again.")
            result = buy_shop_item_response(uid, index)
            if result["error_code"] == budget.LIMIT_ERROR:
                abort(409, f"This would exceed your {budget.dollars(budget.LIMIT_CENTS)} virtual shop budget. It resets at 00:00 UTC.")
            if result["error_code"]:
                abort(409, "This reward is locked. Check the purchase limit and previous steps.")
            return redirect(url_for(".page", character=sn, granted=index, find=query), code=303)

        sn = sn if sn in characters else next(iter(characters), None)
        products = []
        remaining = None
        title = product_names()
        if sn:
            uid = characters[sn][0]
            player = db.get_player(uid)
            remaining = budget.balance(player)["remaining_cents"]
            purchases = db.get_shop_purchases(uid)
            def current_count(index):
                previous = purchases.get(str(index), {})
                scope = shop.by_index[index]["scope"]
                return 0 if reset_due(scope, previous.get("last_buy")) else previous.get("count", 0)

            for index, row in sorted(shop.by_index.items()):
                if row["currency"] != "pay":
                    continue
                meta = purchases.get(str(index), {})
                count = current_count(index)
                limit = row["limit_count"]
                prev = row["must_buy_index"]
                status = ""
                if limit > 0 and count >= limit:
                    status = "Claimed"
                elif prev and not current_count(prev):
                    status = f"Requires {prev}"
                elif remaining is not None and row["virtual_cents"] > remaining:
                    status = "Over budget"
                name = title.get(str(index), row["name"])
                lines = details(row)
                if query and query.casefold() not in " ".join([name, str(index), *lines]).casefold():
                    continue
                amount = row["reward_amount"]
                reward = row["reward_type"]
                if reward == "Item":
                    reward = describe_item(row["reward_index"])
                products.append(dict(index=index, name=name, lines=lines,
                                     cost=budget.dollars(row["virtual_cents"]),
                                     reward=f"{amount:,} {reward}" if amount else reward,
                                     token=token(sn, index, meta, player), status=status))
        return render_template("grants.html", sn=sn, products=products, query=query,
                               remaining=budget.dollars(remaining) if remaining is not None else None,
                               daily_limit=budget.dollars(budget.LIMIT_CENTS),
                               wallet=db.get_currency(characters[sn][0]) if sn else {},
                               granted=title.get(request.args.get("granted")),
                               characters=[(n, name) for n, (_, name) in characters.items()])
