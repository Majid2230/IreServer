using System;
using UnityEngine;

namespace Ire
{
    [Serializable]
    public class SystemData_Dungeon : SystemData_Base
    {
        [SerializeField]
        public SDataDungeon[] data;
    }
}
