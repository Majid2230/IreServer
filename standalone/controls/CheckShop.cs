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
        Check(after.Instructions.Count-before.Instructions.Count==(card?12:15),"only price hooks "+name);
        if(!card) Check(after.Instructions.Count(i=>i.Operand is MethodReference &&
            ((MethodReference)i.Operand).Name=="ConfirmPrice")==1,"allowance preview");
        foreach(var ins in edits){
          Check(((MethodReference)ins.Next.Operand).Name=="set_Text","setter");
          if(card)Check(((VariableDefinition)ins.Previous.Operand).VariableType.FullName=="Ire.SDataPremiumShop","card item");
          else Check(ins.Previous.Previous.OpCode==OpCodes.Ldarg_0&&((FieldReference)ins.Previous.Operand).Name=="premium","premium");
        }
     }
     var hone = game.GetType("Ire.BonusResetConfirm");
     var material = hone.Methods.Single(m => m.Name == "SetMaterialData");
     var guard = material.Body.Instructions;
     Check(guard[0].OpCode == OpCodes.Ldarg_1 && guard[1].OpCode == OpCodes.Ldarg_2 &&
           guard[2].OpCode == OpCodes.Call && ((MethodReference)guard[2].Operand).Name == "ShowIngredient" &&
           guard[3].OpCode == OpCodes.Brtrue && guard[3].Operand == guard[5] &&
           guard[4].OpCode == OpCodes.Ret, "guard blank Hone controls before touching item data");
     var setup = hone.Methods.Single(m => m.Name == "SetBonusResetConfirm").Body;
     Check(setup.Instructions.Count(i => i.Operand is MethodReference &&
           ((MethodReference)i.Operand).Name == "Needed" && i.Next.OpCode == OpCodes.Stfld &&
           ((FieldReference)i.Next.Operand).Name == "mains") == 1, "Hone list shared with debit");
     Console.WriteLine("Hone payment list and unused slot guard verified.");
     foreach(var name in new[]{"Purchase","Reissue","RetrieveProducts"}){
        var fn=game.GetType("Ire.InAppPurchaseMgr").Methods.Single(x=>x.Name==name);
        Check(!fn.Body.Instructions.Any(i=>i.Operand is MethodReference),"billing");
     }
     Console.WriteLine("6 card and 4 confirm price labels linked. Native shop control flow intact. No billing calls.");
  }
}
