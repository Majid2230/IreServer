# DaungenFiles

This folder collects every resource that is needed to rebuild the `dungeon.10birds` AssetBundle from the live game data.

## Contents

- `SystemData_Dungeon/` – a Unity 2020+ project trimmed down to only the assets required for the dungeon bundle.  The Editor script at `Assets/Editor/BuildDungeonBundle.cs` mirrors the workflow we previously used for `inventorydata.10birds` and consumes the CSV-style `SystemData_Dungeon.txt` text asset to populate the `SystemData_Dungeon` ScriptableObject before building an Android AssetBundle.  (The previous `.zip` copy of the project has been dropped to keep the repository binary-free.)
- `Dungeon.10birds/` – a staging folder Unity can write into when producing the bundle.  No AssetBundle is checked in; run the build process described below to generate one locally when needed.

## Building the bundle

1. Open the Unity project in `SystemData_Dungeon/`.
2. Update `Assets/TextAssets/SystemData_Dungeon.txt` with any dungeon metadata.  The CSV now mirrors the live header – `Index`, `Name`, `Tab`, `OpenGem`, `WaitingTimeForFreePlay`, `EXP`, `Gold`, `RewardItemTable`, `RewardItemCount`, `ReviveLimit`, `QuestIndex`, `TitleImage` – and the default rows were rebuilt by cross-referencing the quest table in `DB_Data/SystemData_Quest.csv` so the revive and reward values line up with the client data contract.
3. In the Unity Editor, use **Ire → Create → Ensure SystemData_Dungeon asset** to make sure the ScriptableObject container exists.
4. Run **Ire → Build → dungeon.10birds (Android)** to build the AssetBundle.  The produced bundle is placed under `SystemData_Dungeon/Assets/AssetBundles/Android/dungeon.10birds` inside the project.
5. To stage a patch for the server, open **Ire → Build → dungeon.10birds (Android Patch...)**, set the desired client (`251`) and patch (`0`) numbers, and enable *Copy Manifest* if you need the manifest file.  The helper copies the result into the Unity project’s `patch/Android/<client>/<patch>/` directory, the repo-level `DaungenFiles/Dungeon.10birds/` staging folder, and any ancestor `patch/Android/<client>/<patch>/` trees it discovers so you can drop the bundle straight into a live patch layout without committing it to Git.

> **Note:** AssetBundles such as `dungeon.10birds` are intentionally excluded from Git to keep the repository source-only.  After building, distribute the bundle through your deployment pipeline rather than committing it.
