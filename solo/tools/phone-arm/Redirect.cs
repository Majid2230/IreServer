using System;
using System.IO;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

// Retarget exactly the two live network calls and the backing constant.
static class Redirect
{
    const string Check = "http://10.0.2.2/service/serviceCheck";
    const string Patch = "http://10.0.2.2:8080/patch/";
    static void Rewrite(ModuleDefinition dll, string orig1, string orig2, string dest1, string dest2)
    {
        int a = 0, b = 0;
        foreach (var type in dll.GetTypes())
        foreach (var method in type.Methods.Where(m => m.HasBody))
        foreach (var ins in method.Body.Instructions) {
            if (ins.OpCode != OpCodes.Ldstr) continue;
            string text = (string)ins.Operand;
            if (text == orig1 || text == orig2) {
                if (!type.FullName.StartsWith("Ire.LocalServices/") || !type.FullName.Contains("Connect"))
                    throw new Exception("Unexpected endpoint location");
                if (text == orig1) { a++; ins.Operand = dest1; }
                if (text == orig2) { b++; ins.Operand = dest2; }
            } else if (text.Contains("10.0.2.2")) throw new Exception("Unmapped emulator URL");
        }
        var field = dll.GetType("Ire.LocalServices").Fields.Single(f => f.Name == "Endpoint");
        if (a != 1 || b != 1 || (string)field.Constant != orig2) throw new Exception("Unexpected reference count");
        field.Constant = dest2;
    }
    static string Code(ModuleDefinition dll) {
        return String.Join("\n", dll.GetTypes().SelectMany(t => t.Methods).Select(m =>
            m.FullName + (m.HasBody ? String.Join("\n", m.Body.Instructions.Select(i => i.ToString())) : "")));
    }
    public static void Main() {
        string root = File.ReadAllText("base.txt").Trim().TrimEnd('/');
        string check = root + "/service/serviceCheck", patch = root + "/patch/";
        var dll = ModuleDefinition.ReadModule("IreExpansion.dll");
        Rewrite(dll, Check, Patch, check, patch);
        string expected = Code(dll);
        dll.Write("result.dll");
        var result = ModuleDefinition.ReadModule("result.dll");
        Rewrite(result, check, patch, check, patch);
        if (Code(result) != expected) throw new Exception("Unexpected IL change after saving");
    }
}
