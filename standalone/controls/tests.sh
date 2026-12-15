#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../baked55"
image="${IRE_MONO_IMAGE:-ire-standalone-mono:49}"
if docker image inspect "$image" >/dev/null 2>&1; then
    export IRE_BOSS_MONO_IMAGE="$image"
fi
export PYTHONPATH="$PWD:$PWD/tests${PYTHONPATH:+:$PYTHONPATH}"
python3 -B -m unittest -q test_arsenal47 test_exp_plus test_exp_practice test_journey \
    test_bulk_sales test_campaign_pickups test_scavenging test_inventory_boxes test_local_offers test_operating test_relics test_rerolls47 test_shop \
    test_unlimited_testing test_virtual_budget test_workshop
