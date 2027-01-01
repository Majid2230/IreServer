#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../baked106"
image="${IRE_MONO_IMAGE:-ire-standalone-mono:49}"
if docker image inspect "$image" >/dev/null 2>&1; then
    export IRE_BOSS_MONO_IMAGE="$image"
fi
export PYTHONPATH="$PWD:$PWD/tests${PYTHONPATH:+:$PYTHONPATH}"
python3 -B -m unittest -q test_edition62 test_edition67 test_edition69 test_edition70 test_edition71 test_edition72 test_edition73 test_edition74 test_edition75 test_edition76 test_edition77 test_edition78 test_edition79 test_edition80 test_edition81 test_edition82 test_edition84 test_edition86 test_edition87 test_edition88 test_edition90 test_edition91 test_edition104 test_edition106 test_exp_player_levels test_edition92 test_edition93 test_exp_world test_exp_books test_exp_class_floor test_solo_expeditions test_solo_plunder test_balance48 test_exp_balance test_challenge_progression test_solo_season_rewards test_bridge_progression test_arsenal47 test_exp_plus test_exp_practice test_journey \
    test_collection_routes test_solo_collection_buffs test_grouped_dungeons test_solo_dungeons test_discovery test_return_gear \
    test_bulk_sales test_campaign_pickups test_scavenging test_loot60 test_inventory_boxes test_local_offers test_operating test_relics test_rerolls47 test_shop test_solo_market \
    test_unlimited_testing test_virtual_budget test_shop_clock test_edition100 test_workshop \
    test_combat_bindings61 test_rift_ranks test_rift_repeat test_rift_attempts test_boss_pickup_counts test_prelude_summons test_klaus_offerings test_forgotten_rewards test_solo_boss_progression test_solo_guild_raid test_native_recipes56 test_compose_trinkets56 test_rift_forge \
    test_exp_returns test_exp_loot test_forgotten_items test_exp_gear test_inventory test_guide_resume test_daily test_gauntlet test_hunter97
python3 -B ../controls/verify_trials96.py
python3 -B ../controls/measure_timing.py
python3 -B ../controls/measure_timing.py --stress
python3 -B ../controls/verify_rift75.py
bash ../controls/test_pairs.sh
