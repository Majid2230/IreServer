using System;
using System.Reflection;
using System.Runtime.Serialization;
using Ire;
public static class TestEndgame {
  static void Check(bool b) {if(!b) throw new Exception("Incorrect level scaling");}
  static void Main() {
    var field=typeof(MoveController).GetField("level",BindingFlags.NonPublic|BindingFlags.Instance);
    var player=(PlayerController)FormatterServices.GetUninitializedObject(typeof(PlayerController));
    var enemy=(MonsterController)FormatterServices.GetUninitializedObject(typeof(MonsterController));
    for(int l=1;l<=150;l++){
      Check(Endgame.Grade(l)==(l<=120?(l+5)/6:l<=130?21:l<=140?22:23));
      Check(Endgame.RewardLevel(l)==Math.Min(l,120));
      Check(Math.Abs(Endgame.Growth(l)-(1+Math.Max(0,l-120)/600f))<1e-6);
      field.SetValue(player,l);field.SetValue(enemy,l);
      Check(Endgame.AttackLevel(player)==Math.Min(l,120));
      Check(Endgame.AttackLevel(enemy)==l);
    }
    Check(Endgame.Grade(151)==23 && Endgame.Growth(151)==Endgame.Growth(150));
    Console.WriteLine("Endgame: 150 levels, 23 grades, player and enemy scaling OK");
  }
}
