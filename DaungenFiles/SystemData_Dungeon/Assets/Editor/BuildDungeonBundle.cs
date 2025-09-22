#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Ire;
using UnityEditor;
using UnityEngine;

/// <summary>
/// Builds "dungeon.10birds" from the SystemData_Dungeon.txt TextAsset using
/// ScriptableObject containers matching the live game's data contract.
/// Provides helpers for exporting the bundle into the patch directory layout
/// required by the dedicated server.
/// </summary>
public static class BuildDungeonBundle
{
    private const string AssetBundleName = "dungeon.10birds";
    private const string TxtPath = "Assets/TextAssets/SystemData_Dungeon.txt";
    private const string AssetPath = "Assets/bm_root/systemdata/asset/systemdata_dungeon.asset";
    private const string BundleRoot = "Assets/AssetBundles";
    private const string PatchRelativeRoot = "patch/Android";
    private const string DungeonFilesStagingRelative = "../Dungeon.10birds";
    private const string DefaultPatchClientVersion = "251";
    private const string DefaultPatchVersion = "0";
    private const string PrefClientKey = "Ire.BuildDungeonBundle.ClientVersion";
    private const string PrefPatchKey = "Ire.BuildDungeonBundle.PatchVersion";
    private const string PrefCopyManifestKey = "Ire.BuildDungeonBundle.CopyManifest";
    private static readonly int[] EmptyQuestIndex = new int[0];

    [MenuItem("Ire/Create/Ensure SystemData_Dungeon asset")]
    private static void EnsureAssetOnly()
    {
        PrepareContainer();
        Debug.Log("[BuildDungeonBundle] Ensured container exists at " + AssetPath);
    }

    [MenuItem("Ire/Build/dungeon.10birds (Android)")]
    private static void BuildAndroid()
    {
        BuildAndroidInternal(null);
    }

    [MenuItem("Ire/Build/dungeon.10birds (Android Patch...)")]
    private static void BuildAndroidPatchMenu()
    {
        DungeonPatchBuildWindow.Open();
    }

    private static void BuildAndroidPatch(string clientVersion, string patchVersion, bool copyManifest)
    {
        BuildAndroidInternal(new PatchOptions(clientVersion, patchVersion, copyManifest));
    }

    private static void BuildAndroidInternal(PatchOptions patchOptions)
    {
        SystemData_Dungeon container = PrepareContainer();
        if (container == null)
        {
            Debug.LogError("[BuildDungeonBundle] Unable to create SystemData_Dungeon container.");
            return;
        }

        if (!PopulateFromCsv(container))
        {
            Debug.LogError("[BuildDungeonBundle] Populate failed; aborting build.");
            return;
        }

        string builtBundlePath = BuildBundle(container);
        if (string.IsNullOrEmpty(builtBundlePath))
        {
            Debug.LogError("[BuildDungeonBundle] Build failed; bundle path is empty.");
            return;
        }

        if (patchOptions != null)
        {
            CopyBundleToPatch(builtBundlePath, patchOptions);
        }
    }

    private static SystemData_Dungeon PrepareContainer()
    {
        EnsureFolder(Path.GetDirectoryName(AssetPath));
        SystemData_Dungeon asset = AssetDatabase.LoadAssetAtPath<SystemData_Dungeon>(AssetPath);
        if (asset == null)
        {
            asset = ScriptableObject.CreateInstance<SystemData_Dungeon>();
            asset.name = "SystemData_Dungeon";
            AssetDatabase.CreateAsset(asset, AssetPath);
        }
        return asset;
    }

    private static bool PopulateFromCsv(SystemData_Dungeon asset)
    {
        TextAsset txt = AssetDatabase.LoadAssetAtPath<TextAsset>(TxtPath);
        if (txt == null)
        {
            Debug.LogError("[BuildDungeonBundle] Missing TextAsset: " + TxtPath);
            return false;
        }

        List<string[]> rows = ReadCsv(txt.text);
        if (rows == null || rows.Count < 2)
        {
            Debug.LogError("[BuildDungeonBundle] CSV does not contain any data rows.");
            return false;
        }

        string[] header = rows[0];
        Dictionary<string, int> columnMap = BuildColumnMap(header);
        if (!columnMap.ContainsKey("Index") || !columnMap.ContainsKey("Name") ||
            !columnMap.ContainsKey("Tab") || !columnMap.ContainsKey("OpenGem") ||
            !columnMap.ContainsKey("WaitingTimeForFreePlay") || !columnMap.ContainsKey("EXP") ||
            !columnMap.ContainsKey("Gold") || !columnMap.ContainsKey("RewardItemTable") ||
            !columnMap.ContainsKey("RewardItemCount") || !columnMap.ContainsKey("ReviveLimit") ||
            !columnMap.ContainsKey("QuestIndex") || !columnMap.ContainsKey("TitleImage"))
        {
            Debug.LogError("[BuildDungeonBundle] CSV header is missing one or more required columns.");
            return false;
        }

        List<SDataDungeon> entries = new List<SDataDungeon>();
        for (int i = 1; i < rows.Count; i++)
        {
            string[] row = rows[i];
            if (IsEmptyRow(row))
            {
                continue;
            }

            try
            {
                entries.Add(ParseRow(row, columnMap));
            }
            catch (Exception ex)
            {
                Debug.LogError(string.Format(CultureInfo.InvariantCulture,
                    "[BuildDungeonBundle] Failed to parse row {0}: {1}\n{2}", i, ex.Message, ex));
                return false;
            }
        }

        entries.Sort((a, b) => a.Index.CompareTo(b.Index));
        asset.data = entries.ToArray();
        EditorUtility.SetDirty(asset);
        AssetDatabase.SaveAssets();
        RefreshAssetDatabase();
        return true;
    }

    private static SDataDungeon ParseRow(string[] row, Dictionary<string, int> columnMap)
    {
        string name = GetCell(row, columnMap, "Name");
        if (IsNullOrWhiteSpace(name))
        {
            throw new FormatException("Dungeon row is missing a Name value.");
        }

        SDataDungeon entry = new SDataDungeon();
        entry.Index = ParseInt(GetCell(row, columnMap, "Index"));
        entry.Tab = ParseInt(GetCell(row, columnMap, "Tab"));
        entry.OpenGem = ParseInt(GetCell(row, columnMap, "OpenGem"));
        entry.WaitingTimeForFreePlay = ParseInt(GetCell(row, columnMap, "WaitingTimeForFreePlay"));
        entry.Exp = ParseInt(GetCell(row, columnMap, "EXP"));
        entry.Gold = ParseInt(GetCell(row, columnMap, "Gold"));
        int rewardItemTable = ParseInt(GetCell(row, columnMap, "RewardItemTable"));
        int rewardItemCount = ParseInt(GetCell(row, columnMap, "RewardItemCount"));
        int reviveLimit = ParseInt(GetCell(row, columnMap, "ReviveLimit"));
        entry.TitleImage = GetCell(row, columnMap, "TitleImage") ?? string.Empty;
        entry.QuestIndex = ParseQuestIndex(GetCell(row, columnMap, "QuestIndex"));
        ValidateRewardData(entry.Index, name, rewardItemTable, rewardItemCount, reviveLimit);
        return entry;
    }


    private static string GetCell(string[] row, Dictionary<string, int> columnMap, string name)
    {
        int column;
        if (!columnMap.TryGetValue(name, out column))
        {
            return string.Empty;
        }
        if (column >= row.Length)
        {
            return string.Empty;
        }
        return row[column];
    }

    private static int ParseInt(string text)
    {
        if (string.IsNullOrEmpty(text))
        {
            return 0;
        }
        int value;
        if (!int.TryParse(text, NumberStyles.Integer, CultureInfo.InvariantCulture, out value))
        {
            throw new FormatException("Unable to parse integer from '" + text + "'.");
        }
        return value;
    }

    private static int[] ParseQuestIndex(string text)
    {
        if (string.IsNullOrEmpty(text))
        {
            return EmptyQuestIndex;
        }

        string trimmed = text.Trim();
        if (trimmed.Length >= 2 && trimmed[0] == '[' && trimmed[trimmed.Length - 1] == ']')
        {
            trimmed = trimmed.Substring(1, trimmed.Length - 2);
        }

        string[] parts = trimmed.Split(new[] { ',', ';', '|', ' ' }, StringSplitOptions.RemoveEmptyEntries);
        List<int> values = new List<int>();
        for (int i = 0; i < parts.Length; i++)
        {
            string cell = parts[i].Trim();
            if (string.IsNullOrEmpty(cell))
            {
                continue;
            }
            values.Add(ParseInt(cell));
        }
        return values.ToArray();
    }

    private static string BuildBundle(SystemData_Dungeon asset)
    {
        EnsureFolder("Assets");
        EnsureFolder(BundleRoot);
        string platformDir = Path.Combine(BundleRoot, "Android").Replace("\\", "/");
        EnsureFolder(platformDir);

        BuildTarget previousTarget = EditorUserBuildSettings.activeBuildTarget;
#if UNITY_5_5_OR_NEWER
        BuildTargetGroup previousGroup = BuildPipeline.GetBuildTargetGroup(previousTarget);
        EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
#else
        EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTarget.Android);
#endif

        try
        {
            AssetDatabase.SaveAssets();
            RefreshAssetDatabase();

            AssetBundleBuild build = new AssetBundleBuild
            {
                assetBundleName = AssetBundleName,
                assetNames = new[] { AssetPath }
            };

            AssetBundleManifest manifest = BuildPipeline.BuildAssetBundles(
                platformDir,
                new[] { build },
                BuildAssetBundleOptions.ForceRebuildAssetBundle,
                BuildTarget.Android);

            if (manifest == null)
            {
                Debug.LogError("[BuildDungeonBundle] BuildPipeline returned null manifest.");
                return string.Empty;
            }

            string bundlePath = Path.Combine(platformDir, AssetBundleName).Replace("\\", "/");
            string strayBundle = Path.Combine(platformDir, Path.GetFileName(platformDir));
            TryDelete(strayBundle);
            TryDelete(strayBundle + ".manifest");

            Debug.Log("[BuildDungeonBundle] \u2713 Built " + bundlePath);
            return bundlePath;
        }
        finally
        {
            RestoreBuildTarget(previousTarget
#if UNITY_5_5_OR_NEWER
                , previousGroup
#endif
            );
            RefreshAssetDatabase();
        }
    }

    private static void CopyBundleToPatch(string bundlePath, PatchOptions options)
    {
        if (!File.Exists(bundlePath))
        {
            Debug.LogError("[BuildDungeonBundle] Bundle not found at " + bundlePath);
            return;
        }

        string projectRoot = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
        string patchRelative = Path.Combine(
            Path.Combine(PatchRelativeRoot, options.ClientVersion),
            options.PatchVersion);

        HashSet<string> destinations = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            Path.GetFullPath(Path.Combine(projectRoot, patchRelative)),
            Path.GetFullPath(Path.Combine(projectRoot, DungeonFilesStagingRelative))
        };

        DirectoryInfo current = new DirectoryInfo(projectRoot).Parent;
        while (current != null)
        {
            string candidatePatchRoot = Path.Combine(current.FullName, PatchRelativeRoot);
            if (Directory.Exists(candidatePatchRoot))
            {
                destinations.Add(Path.GetFullPath(Path.Combine(current.FullName, patchRelative)));
            }
            current = current.Parent;
        }

        string sourceManifest = bundlePath + ".manifest";

        foreach (string destinationDir in destinations)
        {
            EnsureDirectoryOnDisk(destinationDir);

            string destinationBundle = Path.Combine(destinationDir, AssetBundleName);
            File.Copy(bundlePath, destinationBundle, true);
            Debug.Log("[BuildDungeonBundle] \u2713 Copied bundle to " + destinationBundle);

            if (options.CopyManifest && File.Exists(sourceManifest))
            {
                string destinationManifest = destinationBundle + ".manifest";
                File.Copy(sourceManifest, destinationManifest, true);
                Debug.Log("[BuildDungeonBundle] \u2713 Copied manifest to " + destinationManifest);
            }
        }
    }

    private static Dictionary<string, int> BuildColumnMap(string[] header)
    {
        Dictionary<string, int> map = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        for (int i = 0; i < header.Length; i++)
        {
            string key = header[i] ?? string.Empty;
            key = key.Trim();
            if (key.Length == 0)
            {
                continue;
            }
            if (!map.ContainsKey(key))
            {
                map.Add(key, i);
            }
        }
        return map;
    }

    private static bool IsEmptyRow(string[] row)
    {
        if (row == null)
        {
            return true;
        }
        for (int i = 0; i < row.Length; i++)
        {
            if (!IsNullOrWhiteSpace(row[i]))
            {
                return false;
            }
        }
        return true;
    }

    private static List<string[]> ReadCsv(string text)
    {
        List<string[]> rows = new List<string[]>();
        if (string.IsNullOrEmpty(text))
        {
            return rows;
        }

        using (StringReader reader = new StringReader(text))
        {
            string line;
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length == 0)
                {
                    continue;
                }
                rows.Add(ParseCsvLine(line));
            }
        }
        return rows;
    }

    private static string[] ParseCsvLine(string line)
    {
        List<string> cells = new List<string>();
        StringBuilder sb = new StringBuilder();
        bool inQuotes = false;

        for (int i = 0; i < line.Length; i++)
        {
            char ch = line[i];
            if (ch == '\"')
            {
                if (inQuotes && i + 1 < line.Length && line[i + 1] == '\"')
                {
                    sb.Append('\"');
                    i++;
                }
                else
                {
                    inQuotes = !inQuotes;
                }
            }
            else if (!inQuotes && (ch == ',' || ch == ';' || ch == '\t'))
            {
                cells.Add(sb.ToString());
                sb.Length = 0;
            }
            else
            {
                sb.Append(ch);
            }
        }

        cells.Add(sb.ToString());
        for (int i = 0; i < cells.Count; i++)
        {
            cells[i] = cells[i].Trim();
        }
        return cells.ToArray();
    }

    private static void EnsureFolder(string path)
    {
        if (string.IsNullOrEmpty(path))
        {
            return;
        }
        path = path.Replace("\\", "/");
        string[] parts = path.Split('/');
        StringBuilder current = new StringBuilder();
        for (int i = 0; i < parts.Length; i++)
        {
            if (parts[i].Length == 0)
            {
                continue;
            }
            if (current.Length > 0)
            {
                current.Append('/');
            }
            current.Append(parts[i]);
            if (!AssetDatabase.IsValidFolder(current.ToString()))
            {
                string parent = Path.GetDirectoryName(current.ToString());
                if (string.IsNullOrEmpty(parent))
                {
                    parent = string.Empty;
                }
                AssetDatabase.CreateFolder(parent, parts[i]);
            }
        }
    }

    private static void EnsureDirectoryOnDisk(string path)
    {
        if (string.IsNullOrEmpty(path))
        {
            return;
        }
        if (!Directory.Exists(path))
        {
            Directory.CreateDirectory(path);
        }
    }

    private static void TryDelete(string path)
    {
        if (File.Exists(path))
        {
            File.Delete(path);
        }
    }

    private static string SanitizeVersion(string version, string fallback)
    {
        if (IsNullOrWhiteSpace(version))
        {
            return fallback;
        }

        string trimmed = version.Trim();
        char[] invalid = Path.GetInvalidFileNameChars();
        StringBuilder builder = new StringBuilder(trimmed.Length);
        for (int i = 0; i < trimmed.Length; i++)
        {
            char ch = trimmed[i];
            if (Array.IndexOf(invalid, ch) >= 0 || ch == Path.DirectorySeparatorChar || ch == Path.AltDirectorySeparatorChar)
            {
                continue;
            }
            builder.Append(ch);
        }

        if (builder.Length == 0)
        {
            return fallback;
        }
        return builder.ToString();
    }

    private sealed class PatchOptions
    {
        public readonly string ClientVersion;
        public readonly string PatchVersion;
        public readonly bool CopyManifest;

        public PatchOptions(string clientVersion, string patchVersion, bool copyManifest)
        {
            ClientVersion = clientVersion;
            PatchVersion = patchVersion;
            CopyManifest = copyManifest;
        }
    }

    private sealed class DungeonPatchBuildWindow : EditorWindow
    {
        private string clientVersion;
        private string patchVersion;
        private bool copyManifest;

        public static void Open()
        {
            DungeonPatchBuildWindow window = GetWindow<DungeonPatchBuildWindow>(true, "Dungeon Patch Builder", true);
            window.minSize = new Vector2(360f, 140f);
            window.maxSize = new Vector2(500f, 200f);
            window.Initialize();
            window.Show();
        }

        private void Initialize()
        {
            clientVersion = EditorPrefs.GetString(PrefClientKey, DefaultPatchClientVersion);
            patchVersion = EditorPrefs.GetString(PrefPatchKey, DefaultPatchVersion);
            copyManifest = EditorPrefs.GetBool(PrefCopyManifestKey, true);
        }

        private void OnGUI()
        {
            GUILayout.Label("Patch Build Settings", EditorStyles.boldLabel);
            clientVersion = EditorGUILayout.TextField(new GUIContent("Client Version", "Folder inside 'patch/Android' that matches the client build."), clientVersion);
            patchVersion = EditorGUILayout.TextField(new GUIContent("Patch Version", "Sub-folder that will receive the bundle."), patchVersion);
            copyManifest = EditorGUILayout.ToggleLeft(new GUIContent("Copy manifest alongside bundle", "Also copy the Unity-generated manifest file."), copyManifest);

            GUILayout.FlexibleSpace();
            bool disableButton = IsNullOrWhiteSpace(clientVersion) || IsNullOrWhiteSpace(patchVersion);
            EditorGUI.BeginDisabledGroup(disableButton);
            if (GUILayout.Button("Build Patch Bundle", GUILayout.Height(28f)))
            {
                string sanitizedClient = SanitizeVersion(clientVersion, DefaultPatchClientVersion);
                string sanitizedPatch = SanitizeVersion(patchVersion, DefaultPatchVersion);

                if (!string.Equals(sanitizedClient, clientVersion, StringComparison.Ordinal) ||
                    !string.Equals(sanitizedPatch, patchVersion, StringComparison.Ordinal))
                {
                    Debug.LogWarning("[BuildDungeonBundle] Version values contained invalid characters and were sanitized.");
                }

                clientVersion = sanitizedClient;
                patchVersion = sanitizedPatch;

                EditorPrefs.SetString(PrefClientKey, clientVersion);
                EditorPrefs.SetString(PrefPatchKey, patchVersion);
                EditorPrefs.SetBool(PrefCopyManifestKey, copyManifest);

                Close();
                BuildAndroidPatch(clientVersion, patchVersion, copyManifest);
            }
            EditorGUI.EndDisabledGroup();
        }
    }

    private static void RefreshAssetDatabase()
    {
#if UNITY_2017_3_OR_NEWER
        AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
#else
        AssetDatabase.Refresh();
#endif
    }

    private static void RestoreBuildTarget(BuildTarget previousTarget
#if UNITY_5_5_OR_NEWER
        , BuildTargetGroup previousGroup
#endif
    )
    {
#if UNITY_5_5_OR_NEWER
        if (previousTarget != BuildTarget.Android)
        {
            EditorUserBuildSettings.SwitchActiveBuildTarget(previousGroup, previousTarget);
        }
#else
        if (previousTarget != BuildTarget.Android)
        {
            EditorUserBuildSettings.SwitchActiveBuildTarget(previousTarget);
        }
#endif
    }

    private static bool IsNullOrWhiteSpace(string value)
    {
        if (value == null)
        {
            return true;
        }

        for (int i = 0; i < value.Length; i++)
        {
            if (!char.IsWhiteSpace(value[i]))
            {
                return false;
            }
        }

        return true;
    }

    private static void ValidateRewardData(int index, string name, int rewardItemTable, int rewardItemCount, int reviveLimit)
    {
        if (rewardItemTable < 0)
        {
            throw new FormatException(string.Format(CultureInfo.InvariantCulture,
                "RewardItemTable for dungeon {0} ({1}) cannot be negative.", index, name));
        }

        if (rewardItemCount < 0)
        {
            throw new FormatException(string.Format(CultureInfo.InvariantCulture,
                "RewardItemCount for dungeon {0} ({1}) cannot be negative.", index, name));
        }

        if (reviveLimit <= 0)
        {
            Debug.LogWarning(string.Format(CultureInfo.InvariantCulture,
                "[BuildDungeonBundle] Dungeon {0} ({1}) uses a revive limit of {2}. Verify this matches the live data.",
                index, name, reviveLimit));
        }
    }
}
#endif
