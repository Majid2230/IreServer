using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;
class CheckShop {
  static void Check(bool val, string note) { if(!val)throw new Exception(note); }
  static void Main(){
     var orig=ModuleDefinition.ReadModule("/refs/Assembly-CSharp.dll");
     var game=ModuleDefinition.ReadModule("/out/Assembly-CSharp.dll");
     foreach(var entry in new[]{"ShopTabControl:SetList","PremiumShopPopup:SetData"}){
        var type=entry.Split(':')[0]; var name=entry.Split(':')[1];
        var before=orig.GetType("Ire."+type).Methods.Single(x=>x.Name==name).Body;
        var after=game.GetType("Ire."+type).Methods.Single(x=>x.Name==name).Body;
        var card=type=="ShopTabControl";
        var edits=after.Instructions.Where(i=>i.Operand is MethodReference&&((MethodReference)i.Operand).Name=="ShopPrice").ToArray();
        Check(edits.Length==(card?6:4),"count "+name);
        Check(after.Instructions.Count-before.Instructions.Count==(card?12:12),"only price hooks "+name);
        foreach(var ins in edits){
          Check(((MethodReference)ins.Next.Operand).Name=="set_Text","setter");
          if(card)Check(((VariableDefinition)ins.Previous.Operand).VariableType.FullName=="Ire.SDataPremiumShop","card item");
          else Check(ins.Previous.Previous.OpCode==OpCodes.Ldarg_0&&((FieldReference)ins.Previous.Operand).Name=="premium","premium");
        }
     }
     foreach(var name in new[]{"Purchase","Reissue","RetrieveProducts"}){
        var fn=game.GetType("Ire.InAppPurchaseMgr").Methods.Single(x=>x.Name==name);
        Check(!fn.Body.Instructions.Any(i=>i.Operand is MethodReference),"billing");
     }
     Console.WriteLine("6 card and 4 confirm price labels linked. Native shop control flow intact. No billing calls.");
  }
}
