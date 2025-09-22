using System;
using UnityEngine;

namespace Ire
{
    [Serializable]
    public class SDataDungeon
    {
        [SerializeField]
        public int Index;

        [SerializeField]
        public int Tab;

        [SerializeField]
        public int OpenGem;

        [SerializeField]
        public int WaitingTimeForFreePlay;

        [SerializeField]
        public int Exp;

        [SerializeField]
        public int Gold;

        [SerializeField]
        public int[] QuestIndex;

        [SerializeField]
        public string TitleImage;
    }
}
