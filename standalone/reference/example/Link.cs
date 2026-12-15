// Only reads the two toy assemblies built by run.py in its temporary directory.
using System;
using System.Linq;
using Mono.Cecil;
using Mono.Cecil.Cil;

public static class Link
{
    public static void Main()
    {
        using (var card = ModuleDefinition.ReadModule("Card.exe"))
        using (var labels = ModuleDefinition.ReadModule("Labels.dll"))
        {
            var caption = card.GetType("Card").Methods.Single(m =>
                m.FullName == "System.String Card::Caption(System.Int32)");
            var decorate = labels.GetType("Labels").Methods.Single(m =>
                m.FullName == "System.String Labels::Decorate(System.String,System.Int32)");
            var exit = caption.Body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
            if (!caption.IsStatic || !decorate.IsStatic || exit.Next != null)
                throw new InvalidOperationException("Unexpected sample method layout.");

            // The original string is on the stack. Push the rating, then pass
            // both values to Decorate. Its string result feeds the same return.
            var il = caption.Body.GetILProcessor();
            il.InsertBefore(exit, il.Create(OpCodes.Ldarg_0));
            il.InsertBefore(exit, il.Create(OpCodes.Call, card.ImportReference(decorate)));
            card.Write("LinkedCard.exe");
        }
    }
}
