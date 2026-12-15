import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import com.android.tools.smali.dexlib2.*;
import com.android.tools.smali.dexlib2.iface.*;
import com.android.tools.smali.dexlib2.iface.instruction.*;
import com.android.tools.smali.dexlib2.iface.instruction.formats.*;
import com.android.tools.smali.dexlib2.iface.reference.MethodReference;
import com.android.tools.smali.dexlib2.immutable.instruction.*;
import com.android.tools.smali.dexlib2.immutable.reference.ImmutableMethodReference;
import com.android.tools.smali.dexlib2.rewriter.*;

/** Bind this game's Java API to app-private files and local networking at build time. */
public final class UnityDex {
    static final String ADAPTER = "Ldev/armbat/PrivateGameIO;";
    static final String URL = "Ljava/net/URL;";
    static final String ENV = "Landroid/os/Environment;";
    static final Set<String> calls = new TreeSet<>();
    static SortedSet<String> natives(DexFile dex) {
        SortedSet<String> result = new TreeSet<>();
        for (var type: dex.getClasses()) for (var m: type.getMethods()) {
            if ((m.getAccessFlags() & AccessFlags.NATIVE.getValue()) == 0) continue;
            result.add(type.getType()+"\t"+m.getName()+" ("+String.join("", m.getParameterTypes())+")"+m.getReturnType());
        }
        return result;
    }
    static class Local extends InstructionRewriter {
        Local(Rewriters r) { super(r); }
        @Override public Instruction rewrite(Instruction i) {
            if (!(i instanceof ReferenceInstruction ref) || !(ref.getReference() instanceof MethodReference m)) return i;
            String owner = m.getDefiningClass(), method = m.getName();
            boolean storage = owner.equals(ENV) && Set.of("getExternalStorageDirectory", "getExternalStorageState").contains(method);
            boolean http = owner.equals(URL) && method.equals("openConnection");
            if (!storage && !http) return i;
            if (!m.getParameterTypes().isEmpty()) throw new IllegalArgumentException(method);
            calls.add(method);
            var target = new ImmutableMethodReference(ADAPTER, method, http ? List.of(URL) : List.of(), m.getReturnType());
            if (i instanceof Instruction35c op) {
                return new ImmutableInstruction35c(Opcode.INVOKE_STATIC, op.getRegisterCount(),
                    op.getRegisterC(), op.getRegisterD(), op.getRegisterE(), op.getRegisterF(), op.getRegisterG(), target);
            }
            if (i instanceof Instruction3rc op) {
                return new ImmutableInstruction3rc(Opcode.INVOKE_STATIC_RANGE, op.getStartRegister(), op.getRegisterCount(), target);
            }
            throw new IllegalArgumentException(method);
        }
    }
    public static void main(String[] args) throws Exception {
        var original = DexFileFactory.loadDexFile(new File(args[0]), Opcodes.getDefault());
        var rewriter = new DexRewriter(new RewriterModule() {
            @Override public Rewriter<Instruction> getInstructionRewriter(Rewriters rewriters) {
                return new Local(rewriters);
            }
        });
        var dex = rewriter.getDexFileRewriter().rewrite(original);
        DexFileFactory.writeDexFile(args[1], dex);
        var product = DexFileFactory.loadDexFile(new File(args[1]), Opcodes.getDefault());
        if (!calls.equals(Set.of("openConnection","getExternalStorageDirectory","getExternalStorageState")))
            throw new IllegalStateException("Unexpected Java network or file surface "+calls);
        var table = natives(original);
        if (!table.equals(natives(product)) || original.getClasses().size()!=product.getClasses().size() || table.isEmpty())
            throw new IllegalStateException("Unity class or native method mismatch");
        table.addAll(natives(DexFileFactory.loadDexFile(new File(args[2]), Opcodes.getDefault())));
        Files.write(Path.of(args[3]), table);
        System.out.println("Bound "+calls+" with "+table.size()+" native method descriptors.");
    }
}
