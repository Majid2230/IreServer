using UnityEngine;

namespace Ire
{
    public sealed class SunChainView : MonoBehaviour
    {
        const int SceneBuildIndex = 244;
        const int UnsettingSun = 181014;
        const float HalfWidth = .48f;
        const float Top = 12.8f;

        // World coordinates from the six baked Torch meshes in Android scene 175208.
        // Each entry gives the brazier's center X/Z and its lower edge Y.
        static readonly Vector3[][] Torches = {
            new[] { new Vector3(1.484f, 2.3f, -29.325f) },
            new[] { new Vector3(-21.663f, 2.3f, 2.917f), new Vector3(-9.130f, 2.3f, -13.239f) },
            new[] { new Vector3(-8.153f, 3.5f, 4.875f), new Vector3(.664f, 3.5f, -4.103f),
                    new Vector3(2.038f, 3.5f, 8.051f), new Vector3(10.335f, 2.3f, -5.415f),
                    new Vector3(10.723f, 2.3f, 10.359f) },
            new[] { new Vector3(18.213f, 3.5f, -9.972f), new Vector3(23.813f, 3.5f, .701f) },
            new[] { new Vector3(-21.663f, 2.3f, 13.725f), new Vector3(-11.611f, 3.5f, 17.745f),
                    new Vector3(-5.618f, 3.5f, 27.713f), new Vector3(3.755f, 2.3f, 24.433f) },
            new[] { new Vector3(21.787f, 2.3f, 17.215f) },
        };

        readonly MeshRenderer[] meshes = new MeshRenderer[Torches.Length];
        readonly bool[] hidden = new bool[Torches.Length];
        GameMgr game;
        MonsterController boss;
        Camera rendering;
#if SUN_CHAIN_TRACE
        int lastHiddenCount;
#endif

        internal static void Attach(GameMgr game, MonsterController boss)
        {
            if (game == null || boss == null || boss.MonsterIndex != UnsettingSun ||
                boss.gameObject.scene.buildIndex != SceneBuildIndex)
                return;

            var view = game.GetComponent<SunChainView>();
            if (view != null)
            {
                view.boss = boss;
                return;
            }

            var root = GameObject.Find("/RaidBossMap_A/RaidbossMap_01");
            if (root == null || root.scene.buildIndex != SceneBuildIndex)
                return;

            view = game.gameObject.AddComponent<SunChainView>();
            view.game = game;
            view.boss = boss;
            for (int i = 0; i < Torches.Length; i++)
            {
                var torch = root.transform.Find("Torch_0" + (i + 1));
                if (torch != null)
                    view.meshes[i] = torch.GetComponent<MeshRenderer>();
            }
        }

        void OnEnable()
        {
            Camera.onPreCull += ClearSightline;
            Camera.onPostRender += FinishCamera;
        }

        void OnDisable()
        {
            Camera.onPreCull -= ClearSightline;
            Camera.onPostRender -= FinishCamera;
            Restore();
        }

        void ClearSightline(Camera camera)
        {
            if (rendering != null)
                Restore();

            if (game == null || boss == null || boss.HP == null || !boss.HP.IsAlive)
                return;
            var hero = game.LocalPlayer;
            if (hero == null || hero.CameraMan == null || camera.transform != hero.CameraMan.transform)
                return;

            rendering = camera;
            Vector3 eye = camera.transform.position;
            Vector3 body = hero.CachedTransform.position + Vector3.up;
#if SUN_CHAIN_TRACE
            int count = 0;
#endif
            for (int i = 0; i < meshes.Length; i++)
            {
                var mesh = meshes[i];
                if (mesh == null || !mesh.enabled || !Blocks(Torches[i], eye, body))
                    continue;

                // The baked renderer owns the chain and brazier geometry together.
                // Limit the change to the local camera's rendering passes.
                hidden[i] = true;
                mesh.enabled = false;
#if SUN_CHAIN_TRACE
                count++;
#endif
            }
#if SUN_CHAIN_TRACE
            if (lastHiddenCount != count)
            {
                Debug.Log("Sun chains hiding renderers " + count);
                lastHiddenCount = count;
            }
#endif
        }

        internal static bool Blocks(Vector3[] torches, Vector3 eye, Vector3 body)
        {
            Vector3 direction = body - eye;
            foreach (var torch in torches)
            {
                float entry = 0, exit = 1;
                if (Crosses(eye.x, direction.x, torch.x - HalfWidth, torch.x + HalfWidth, ref entry, ref exit) &&
                    Crosses(eye.y, direction.y, torch.y, Top, ref entry, ref exit) &&
                    Crosses(eye.z, direction.z, torch.z - HalfWidth, torch.z + HalfWidth, ref entry, ref exit) &&
                    entry < 1)
                    return true;
            }
            return false;
        }

        static bool Crosses(float origin, float delta, float minimum, float maximum, ref float entry, ref float exit)
        {
            if (Mathf.Abs(delta) < .00001f)
                return origin >= minimum && origin <= maximum;

            float first = (minimum - origin) / delta;
            float last = (maximum - origin) / delta;
            entry = Mathf.Max(entry, Mathf.Min(first, last));
            exit = Mathf.Min(exit, Mathf.Max(first, last));
            return entry <= exit;
        }

        void FinishCamera(Camera camera)
        {
            if (camera == rendering)
                Restore();
        }

        void Restore()
        {
            for (int i = 0; i < meshes.Length; i++)
            {
                if (!hidden[i])
                    continue;
                if (meshes[i] != null)
                    meshes[i].enabled = true;
                hidden[i] = false;
            }
            rendering = null;
        }
    }
}
