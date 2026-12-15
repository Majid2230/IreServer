namespace Ire {
    // The game stores skill percentages in basis points. At 30 bp each the
    // last usable point contributes 10 bp. Do this before independent buffs
    // or equalization, and share the result with inventory and combat.
    public static class PowerLimit {
        public static Ability Normalize(Ability value) {
            if (value != null && value.SkillValues != null) {
                float[] points=value.SkillValues;
                for (int i=4; i<=19 && i<points.Length; ++i) {
                    if ((i==4 || (i>=7 && i<=10) || i>=16) && points[i]>10000f)
                        points[i]=10000f;
                }
            }
            return value;
        }
    }
}
