"""Small PPC32 RELA/apply and direct-call AOT probe, not a Cafe OS loader."""
from dataclasses import dataclass
import struct

ADDR32, ADDR16_LO, ADDR16_HA, REL24 = 1, 4, 6, 10
U32 = (1 << 32) - 1
BLR = 0x4e800020
BCTR, BCTRL = 0x4e800420, 0x4e800421

@dataclass(frozen=True)
class Reloc:
    offset: int
    kind: int
    symbol: int   # resolved guest virtual address, not a symbol table index
    addend: int = 0

def apply_relocations(section: bytes, base: int, relocs) -> bytes:
    """Apply validated relocations to a copy; caller resolves symbols."""
    if not 0 <= base <= U32 or base + len(section) > U32 + 1:
        raise ValueError("invalid guest section range")
    patched = bytearray(section)
    occupied = set()
    for r in relocs:
        if r.kind not in (ADDR32, ADDR16_LO, ADDR16_HA, REL24):
            raise ValueError(f"unsupported relocation {r.kind}")
        width = 2 if r.kind in (ADDR16_LO, ADDR16_HA) else 4
        p = base + r.offset
        if r.offset < 0 or r.offset + width > len(patched) or p % width:
            raise ValueError("unaligned or out-of-range relocation")
        span = range(r.offset, r.offset + width)
        if any(i in occupied for i in span):
            raise ValueError("overlapping relocation")
        occupied.update(span)
        if not 0 <= r.symbol <= U32 or not -(1 << 31) <= r.addend < (1 << 31):
            raise ValueError("invalid resolved symbol or ELF32 addend")
        value = (r.symbol + r.addend) & U32
        if r.kind == ADDR32:
            struct.pack_into(">I", patched, r.offset, value)
        elif r.kind == ADDR16_LO:
            struct.pack_into(">H", patched, r.offset, value & 0xffff)
        elif r.kind == ADDR16_HA:
            struct.pack_into(">H", patched, r.offset, ((value + 0x8000) >> 16) & 0xffff)
        else:
            word = struct.unpack_from(">I", section, r.offset)[0]
            if word >> 26 != 18 or word & 2:
                raise ValueError("REL24 requires a relative PPC b or bl")
            delta = ((value - p + (1 << 31)) & U32) - (1 << 31)
            if delta % 4 or not -(1 << 25) <= delta < (1 << 25):
                raise ValueError("REL24 target out of reach or unaligned")
            struct.pack_into(">I", patched, r.offset,
                             (word & 0xfc000003) | (delta & 0x03fffffc))
    return bytes(patched)

def emit_calls(section: bytes, base: int, funcs: dict[int, int], entry: int) -> str:
    """Emit C for explicit, nonrecursive function ranges with statically resolved BL."""
    if not 0 <= base <= U32 or base % 4 or base + len(section) > U32 + 1:
        raise ValueError("invalid guest section")
    if len(section) > 65536 or len(funcs) > 256:
        raise ValueError("outside prototype size limit")
    if any(not base <= addr or size < 4 or addr+size > base+len(section)
           for addr,size in funcs.items()):
        raise ValueError("function outside section")
    sparse = {addr: section[addr-base:addr-base+size] for addr,size in funcs.items()}
    return emit_sparse_functions(sparse,entry)

def emit_sparse_functions(funcs: dict[int,bytes], entry: int, permit_dynamic=True,
                          *, checkpoint=False, import_calls=None, checkpoint_skips=(), checkpoint_stops=(), probe_blocked_calls=(),
                          local_jump_targets=None, linked_call_targets=None,
                          checkpoint_back_edges=False, checkpoint_indirect_calls=None,
                          checkpoint_diagnostics=False) -> str:
    """Emit C without copying the address gaps between selected functions.

    With checkpoint_diagnostics=True, the harness supplies a passive callback
    void guest_checkpoint_diagnostic(u32 pc, const char *category, int status).
    Stable categories: explicit_stop, uncovered_path, hook_failure and
    memory_refused. A failed hook reports the guest call site. A refused
    simple access reports the instruction PC, not the effective address.
    Normal returns and implicit end-of-prefix exits are silent.
    """
    if type(checkpoint_diagnostics) is not bool or (checkpoint_diagnostics and not checkpoint):
        raise ValueError("checkpoint diagnostics require boolean checkpoint opt-in")
    if entry not in funcs or len(funcs) > 256 or sum(map(len,funcs.values())) > 65536:
        raise ValueError("invalid entry or outside prototype size limit")
    hooks=dict(import_calls or {})
    skips=set(checkpoint_skips)
    stops=set(checkpoint_stops)
    used_stops=set()
    used_skips=set()
    if skips & stops or (stops and not checkpoint):
        raise ValueError("invalid checkpoint stop set")
    if skips and not checkpoint:
        raise ValueError("skips require checkpoint mode")
    if checkpoint and len(funcs)!=1:
        raise ValueError("checkpoint mode requires one bounded prefix")
    if hooks and (not checkpoint or any(not 0<x<=0xffff for x in hooks.values())):
        raise ValueError("import hooks are only allowed for a bounded checkpoint")
    blocked=set(probe_blocked_calls)
    if blocked and checkpoint:
        raise ValueError("blocked direct calls are for complete-function probes")
    used_blocked=set()
    local_table={pc:tuple(targets) for pc,targets in (local_jump_targets or {}).items()}
    if local_table and (checkpoint or not permit_dynamic):
        raise ValueError("local indirect jumps require dynamic non-checkpoint mode")
    used_local=set()
    linked={pc:tuple(dest) for pc,dest in (linked_call_targets or {}).items()}
    if linked and (checkpoint or not permit_dynamic):
        raise ValueError("linked indirect calls require dynamic non-checkpoint mode")
    if any(not dest or len(set(dest))!=len(dest) or not set(dest)<=funcs.keys()
           for dest in linked.values()):
        raise ValueError("empty, duplicate or unknown indirect call target")
    used_linked=set()
    used_hooks=set()
    indirect_hooks=dict(checkpoint_indirect_calls or {})
    if (indirect_hooks or checkpoint_back_edges) and not checkpoint:
        raise ValueError("probe loop and probe callbacks require checkpoint mode")
    if any(not 0<target<=U32 or target%4 or not 0<slot<=0xffff
           for target,slot in indirect_hooks.values()):
        raise ValueError("invalid bounded indirect binding")
    def hook_result(pc, i):
        if not checkpoint_diagnostics:
            return [f"  if (status{i}) return status{i};"]
        return [f"  if (status{i}) {{",
                f'    guest_checkpoint_diagnostic(0x{pc:08x}u, "hook_failure", status{i});',
                f"    return status{i};",
                "  }"]

    def simple_access_guard(pc, i):
        if not checkpoint_diagnostics:
            return [f"  if (!ptr{i}) return -1;"]
        return [f"  if (!ptr{i}) {{",
                f'    guest_checkpoint_diagnostic(0x{pc:08x}u, "memory_refused", -1);',
                "    return -1;",
                "  }"]

    used_indirect_hooks=set()
    prev_end = 0
    bodies, edges, dynamic = {}, {}, set()
    for start, data in sorted(funcs.items()):
        nbytes=len(data)
        if start < prev_end or start % 4 or nbytes < 4 or nbytes % 4 or start+nbytes > U32+1:
            raise ValueError("invalid or overlapping function range")
        prev_end = start+nbytes
        insns = [w for w, in struct.iter_unpack(">I",data)]
        # A stop consumes this exact bctrl before it can touch LR or use CTR.
        # Skips, hook bindings and stops at other PCs grant no exemption.
        if not permit_dynamic and any(
            w == BCTR or (w == BCTRL and not (checkpoint and start + 4*i in stops))
            for i, w in enumerate(insns)
        ):
            raise ValueError(f"unresolved indirect closure in function {start:08x}")
        if checkpoint:
            returns=(insns[-1]==BLR)
            work=insns[:-1] if returns else insns
            for i,w in enumerate(work):
                pc=start+i*4
                if pc not in skips|stops and (w in (BLR,BCTR) or (w==BCTRL and pc not in indirect_hooks) or (w>>26==18 and (w&3) not in (0,1))):
                    raise ValueError("unsupported transfer in checkpoint prefix")
        else:
            if insns[-1] not in (BLR,BCTR) or any(
                w==BLR or (w==BCTR and start+4*i not in local_table)
                for i,w in enumerate(insns[:-1])
            ):
                raise ValueError("only a final BLR or BCTR is supported")
            work=insns[:-1]
            returns=True
        local_sites={}
        for i,w in enumerate(insns):
            pc=start+4*i
            if pc not in local_table or w!=BCTR:
                continue
            targets=local_table[pc]
            if not targets or len(set(targets))!=len(targets) or any(
                dst%4 or not start<dst<start+nbytes for dst in targets
            ):
                raise ValueError("local indirect targets must be aligned labels in the same function")
            local_sites[i]=tuple((dst,(dst-start)//4) for dst in targets)
            used_local.add(pc)
        local_branches={}
        for i,w in enumerate(work):
            if start+i*4 in skips|stops:
                continue
            op=w>>26
            if op==16 or (op==18 and not (w&1)):
                if w&2 or (op==16 and (w&1 or ((w>>21)&31) not in (4,5,12,13,16,17,18,19))):
                    raise ValueError("unsupported branch form")
                sign,mask=(0x8000,0xfffc) if op==16 else (0x02000000,0x03fffffc)
                disp=((w&mask)^sign)-sign
                dest=i+disp//4
                if checkpoint:
                    if not (0<=dest<=len(insns) and (dest>i or checkpoint_back_edges)):
                        raise ValueError("checkpoint branch must stay forward within prefix")
                elif not 0<=dest<len(insns):
                    raise ValueError("branch target must stay within this function")
                local_branches[i]=dest
        labels=set(local_branches.values()) | {
            target_i for targets in local_sites.values() for _,target_i in targets
        }
        def local_dispatch(i):
            out=["  switch (s->ctr & 0xfffffffcu) {"]
            for addr,target_i in local_sites[i]:
                budget="if (!s->loop_budget) return -2; --s->loop_budget; " if target_i<=i else ""
                out.append(f"  case 0x{addr:08x}u: {budget}goto L_{target_i};")
            return out + ["  default: return -3;", "  }"]
        lines, targets = (["  (void)depth;"] if not returns else ["  u32 expected = s->lr;", "  (void)depth;"]), set()
        for i, w in enumerate(work):
            if i in labels:
                lines.append(f"L_{i}: ;")
            pc = start + i * 4
            if pc in stops:
                used_stops.add(pc)
                if checkpoint_diagnostics:
                    lines.append(f'  guest_checkpoint_diagnostic(0x{pc:08x}u, "explicit_stop", 1);')
                lines.append("  return 1; /* explicit checkpoint before the instruction */")
                continue
            if pc in skips:
                used_skips.add(pc)
                if checkpoint_diagnostics:
                    lines.append(f'  guest_checkpoint_diagnostic(0x{pc:08x}u, "uncovered_path", -8);')
                lines.append("  return -8; /* explicitly unimplemented checkpoint path */")
                continue
            d, a = (w >> 21) & 31, (w >> 16) & 31
            if i in local_sites:
                lines += local_dispatch(i)
            elif i in local_branches:
                dest=local_branches[i]
                transit = []
                if dest<=i:
                    transit += ["if (!s->loop_budget) return -2;", "--s->loop_budget;"]
                transit.append(f"goto L_{dest};")
                jump=" ".join(transit)
                if w>>26==16:
                    bo=(w>>21)&31
                    if bo in (16,17,18,19):
                        lines.append("  --s->ctr;")
                        cond="==" if bo&2 else "!="
                        condition=f"s->ctr {cond} 0u"
                    else:
                        bit=31-((w>>16)&31)
                        expected_bit=(bo&8)>>3
                        condition=f"((s->cr >> {bit}) & 1u) == {expected_bit}u"
                    lines.append(f"  if ({condition}) {{ {jump} }}")
                else:
                    lines.extend(f"  {stmt}" for stmt in transit)
            elif (w & 0xfc00ffff) == 0x4c000020 and ((w>>21)&31) in (4,5,12,13):
                if not returns:
                    raise ValueError("conditional LR return without a return contract")
                bit=31-((w>>16)&31)
                expected_bit=((w>>21)&8)>>3
                lines.append(f"  if (((s->cr >> {bit}) & 1u) == {expected_bit}u) return s->lr == expected ? 0 : -1;")
            elif (w & 0xfc6007ff) in (0x7c000040,0x7c000000):
                # cmpw and cmplw; L=1 and reserved bits are rejected.
                b=(w>>11)&31
                field=(w>>23)&7
                shift=(7-field)*4
                xor=" ^ 0x80000000u" if (w&0xfc6007ff)==0x7c000000 else ""
                left,right=f"(s->r[{a}]{xor})",f"(s->r[{b}]{xor})"
                lines += [f"  u32 bits{i} = ({left} < {right} ? 8u : "
                          f"{left} > {right} ? 4u : 2u) | (s->xer >> 31);",
                          f"  s->cr = (s->cr & ~0x{(15<<shift):08x}u) | (bits{i} << {shift});"]
            elif w>>26 in (10,11):
                if w & 0x00600000:
                    raise ValueError("only 32-bit compare-immediate is supported")
                field=(w>>23)&7
                shift=(7-field)*4
                rhs=w&0xffff
                lhs=f"s->r[{a}]"
                if w>>26==11:
                    rhs=(((rhs^0x8000)-0x8000)&U32)^0x80000000
                    lhs=f"({lhs} ^ 0x80000000u)"
                lines.extend([
                    f"  u32 cmp{i} = {lhs};",
                    f"  u32 bits{i} = (cmp{i} < 0x{rhs:08x}u ? 8u : "
                    f"cmp{i} > 0x{rhs:08x}u ? 4u : 2u) | (s->xer >> 31);",
                    f"  s->cr = (s->cr & ~0x{(15<<shift):08x}u) | (bits{i} << {shift});",
                ])
            elif (w & 0xfc000003) == 0x48000001:
                if checkpoint:
                    if pc not in hooks:
                        raise ValueError(f"unbound checkpoint call at {pc:08x}")
                    used_hooks.add(pc)
                    lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                              f"  int status{i} = guest_import(s, {hooks[pc]}u);",
                              *hook_result(pc, i)]
                    continue
                delta = ((w & 0x03fffffc) ^ 0x02000000) - 0x02000000
                target = (pc + delta) & U32
                if pc in blocked:
                    if target in funcs:
                        raise ValueError("cannot block a supplied direct-call target")
                    used_blocked.add(pc)
                    lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                              "  return -8; /* explicitly unavailable probe dependency */"]
                    continue
                if target not in funcs:
                    raise ValueError("call target is not a known function entry")
                targets.add(target)
                lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                          f"  int status{i} = f_{target:08x}(s, depth);",
                          f"  if (status{i}) return status{i};"]
            elif w == BCTRL and pc in indirect_hooks:
                target,slot=indirect_hooks[pc]
                used_indirect_hooks.add(pc)
                lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                          f"  if ((s->ctr & 0xfffffffcu) != 0x{target:08x}u) return -3;",
                          f"  int status{i} = guest_import(s, {slot}u);",
                          *hook_result(pc, i)]
            elif w == BCTRL and pc in linked:
                used_linked.add(pc)
                targets.update(linked[pc])
                lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                          f"  int status{i};",
                          "  if (depth >= 32u) return -4;",
                          "  switch (s->ctr & 0xfffffffcu) {"]
                for addr in linked[pc]:
                    lines.append(f"  case 0x{addr:08x}u: status{i}=f_{addr:08x}(s,depth+1u); break;")
                lines += ["  default: return -3;", "  }", f"  if (status{i}) return status{i};"]
            elif w == BCTRL:
                dynamic.add(start)
                lines += [f"  s->lr = 0x{(pc+4)&U32:08x}u;",
                          f"  int status{i} = dispatch_known(s, s->ctr, depth);",
                          f"  if (status{i}) return status{i};"]
            elif (w & 0xfc1fffff) == 0x7c0802a6:
                lines.append(f"  s->r[{d}] = s->lr;")
            elif (w & 0xfc1fffff) == 0x7c0803a6:
                lines.append(f"  s->lr = s->r[{d}];")
            elif (w & 0xfc1fffff) == 0x7c0902a6:
                lines.append(f"  s->r[{d}] = s->ctr;")
            elif (w & 0xfc1fffff) == 0x7c0903a6:
                lines.append(f"  s->ctr = s->r[{d}];")
            elif (w & 0xfc0007ff) == 0x7c000396:
                b=(w>>11)&31
                lines += [f"  if (!s->r[{b}]) return -15; /* undefined quotient, probe stops */",
                          f"  s->r[{d}] = s->r[{a}] / s->r[{b}];"]
            elif (w & 0xfc0007ff) == 0x7c0001d6:
                b=(w>>11)&31
                lines.append(f"  s->r[{d}] = s->r[{a}] * s->r[{b}];")
            elif (w & 0xfc0007ff) == 0x7c0000f8:
                b=(w>>11)&31
                lines.append(f"  s->r[{a}] = ~(s->r[{d}] | s->r[{b}]);")
            elif (w & 0xfc00ffff) == 0x7c000034:
                lines += [f"  u32 bits{i} = s->r[{d}], zeros{i} = 0u;",
                          f"  for (u32 mask=0x80000000u; mask && !(bits{i} & mask); mask>>=1) ++zeros{i};",
                          f"  s->r[{a}] = zeros{i};"]
            elif (w & 0xfc0007ff) in (0x7c000030,0x7c000430):
                b=(w>>11)&31
                shift_op = ">>" if w&0x400 else "<<"
                lines += [f"  u32 shift{i}=s->r[{b}] & 63u;",
                          f"  s->r[{a}] = shift{i}<32u ? s->r[{d}]{shift_op}shift{i} : 0u;"]
            elif w>>26==8:
                imm=((w&0xffff)^0x8000)-0x8000
                lines += [f"  u32 minuend{i}=(u32){imm}, subtrahend{i}=s->r[{a}];",
                          f"  s->r[{d}] = minuend{i}-subtrahend{i};",
                          f"  s->xer = (s->xer & ~0x20000000u) | (minuend{i}>=subtrahend{i} ? 0x20000000u : 0u);"]
            elif (w & 0xfc0007fe) == 0x7c000050:
                b=(w>>11)&31
                lines.append(f"  s->r[{d}] = s->r[{b}] - s->r[{a}];")
                if w&1:
                    lines += [f"  u32 cr0_{i} = (s->r[{d}] & 0x80000000u ? 8u : s->r[{d}] ? 4u : 2u) | (s->xer >> 31);",
                              f"  s->cr = (s->cr & 0x0fffffffu) | (cr0_{i} << 28);"]
            elif (w & 0xfc0007ff) == 0x7c00012e:
                b=(w>>11)&31
                base_expr=f"s->r[{a}]" if a else "0u"
                lines += [f"  u32 addr{i}={base_expr}+s->r[{b}];",
                          f"  u8 *ptr{i}=ppc_word(s,addr{i},PPC_WRITE);",
                          f"  if (!ptr{i}) return -1;",
                          f"  ppc_store_word(ptr{i},s->r[{d}]);"]
            elif (w & 0xfc0007ff) == 0x7c000214:
                b=(w>>11)&31
                lines.append(f"  s->r[{d}] = s->r[{a}] + s->r[{b}];")
            elif (w & 0xfc00fffe) == 0x7c0000d0:
                # neg with OE=0; unsigned subtraction preserves PPC32 wrap, including INT_MIN.
                lines.append(f"  s->r[{d}] = 0u - s->r[{a}];")
                if w&1:
                    lines += [f"  u32 cr0_{i} = (s->r[{d}] & 0x80000000u ? 8u : s->r[{d}] ? 4u : 2u) | (s->xer >> 31);",
                              f"  s->cr = (s->cr & 0x0fffffffu) | (cr0_{i} << 28);"]
            elif (w & 0xfc0007ff) == 0x7c00016e:
                b=(w>>11)&31
                if not a:
                    raise ValueError("invalid base register for indexed update-form store")
                lines += [f"  u32 addr{i} = s->r[{a}] + s->r[{b}];",
                          f"  u8 *ptr{i} = ppc_word(s, addr{i}, PPC_WRITE);",
                          f"  if (!ptr{i}) return -1;",
                          f"  ppc_store_word(ptr{i}, s->r[{d}]);",
                          f"  s->r[{a}] = addr{i};"]
            elif (w & 0xfc0007ff) in (0x7c00002e,0x7c00006e):
                b=(w>>11)&31
                update=(w & 0x7ff)==0x6e
                if update and (not a or a==d):
                    raise ValueError("invalid base register for indexed update-form load")
                src=f"s->r[{a}]" if a else "0u"
                lines += [f"  u32 addr{i} = {src} + s->r[{b}];",
                          f"  u8 *ptr{i} = ppc_word(s, addr{i}, PPC_READ);",
                          f"  if (!ptr{i}) return -1;",
                          f"  s->r[{d}] = ppc_load_word(ptr{i});"]
                if update:
                    lines.append(f"  s->r[{a}] = addr{i};")
            elif w >> 26 in (20,21):
                sh,mb,me=(w>>11)&31,(w>>6)&31,(w>>1)&31
                valid=range(mb,me+1) if mb<=me else [*range(mb,32),*range(0,me+1)]
                mask=sum(1<<(31-j) for j in valid)
                src=f"s->r[{d}]"
                expr=f"(({src} << {sh}) | ({src} >> {32-sh}))" if sh else src
                keep=f" | (s->r[{a}] & 0x{U32^mask:08x}u)" if w>>26==20 else ""
                lines.append(f"  s->r[{a}] = ({expr} & 0x{mask:08x}u){keep};")
                if w&1:
                    lines += [f"  u32 cr0_{i} = (s->r[{a}] & 0x80000000u ? 8u : s->r[{a}] ? 4u : 2u) | (s->xer >> 31);",
                              f"  s->cr = (s->cr & 0x0fffffffu) | (cr0_{i} << 28);"]
            elif w >> 26 == 24:
                lines.append(f"  s->r[{a}] = s->r[{d}] | 0x{w&0xffff:04x}u;")
            elif w >> 26 == 26:  # xori RA,RS,UI
                lines.append(f"  s->r[{a}] = s->r[{d}] ^ 0x{w&0xffff:04x}u;")
            elif w >> 26 in (46,47):
                load=w>>26==46
                if load and a>=d:
                    raise ValueError("load-multiple overlaps base register")
                mode="PPC_READ" if load else "PPC_WRITE"
                # Validate the complete guest span before modifying architectural state.
                imm=((w&0xffff)^0x8000)-0x8000
                src=f"s->r[{a}]" if a else "0u"
                n=32-d
                lines += [f"  u32 block{i} = {src} + (u32){imm};",
                          f"  if (block{i} > 0x{0xffffffff-4*(n-1):08x}u) return -1;",
                          f"  u8 *ptrs{i}[{n}];",
                          f"  for (u32 j=0; j<{n}u; ++j) {{",
                          f"    ptrs{i}[j]=ppc_word(s,block{i}+4u*j,{mode});",
                          f"    if (!ptrs{i}[j]) return -1;",
                          "  }"]
                if load:
                    lines.append(f"  for (u32 j=0; j<{n}u; ++j) s->r[{d}u+j]=ppc_load_word(ptrs{i}[j]);")
                else:
                    lines.append(f"  for (u32 j=0; j<{n}u; ++j) ppc_store_word(ptrs{i}[j],s->r[{d}u+j]);")
            elif w >> 26 == 63 and ((w >> 1) & 1023) in (40,72,136,264):
                # Scalar, non-record forms only. Never pass a signalling NaN
                # through host floating point, even when source == destination.
                if a or (w & 1):
                    raise ValueError("reserved field or unsupported FPR record form")
                source=(w >> 11) & 31
                suffix={40:" ^ 0x8000000000000000ull",   # fneg
                        72:"",                           # fmr
                        136:" | 0x8000000000000000ull",  # fnabs
                        264:" & 0x7fffffffffffffffull"}  # fabs
                lines.append(f"  s->fpr[{d}] = s->fpr[{source}]{suffix[(w >> 1) & 1023]};")
            elif w >> 26 in (50,51,54,55):
                op=w>>26
                load=op in (50,51)
                if op in (51,55) and not a:
                    raise ValueError("invalid base register for floating update-form transfer")
                src=f"s->r[{a}]" if a else "0u"
                imm=((w&0xffff)^0x8000)-0x8000
                mode="PPC_READ" if load else "PPC_WRITE"
                lines += [f"  u32 addr{i}={src}+(u32){imm};",
                          f"  if (addr{i}&7u) return -1; /* aligned transfer subset */",
                          f"  u8 *hi{i}=ppc_word(s,addr{i},{mode}), *lo{i}=ppc_word(s,addr{i}+4u,{mode});",
                          f"  if (!hi{i}||!lo{i}) return -1;"]
                if load:
                    lines.append(f"  s->fpr[{d}]=((u64)ppc_load_word(hi{i})<<32)|ppc_load_word(lo{i});")
                else:
                    lines += [f"  ppc_store_word(hi{i},(u32)(s->fpr[{d}]>>32));",
                              f"  ppc_store_word(lo{i},(u32)s->fpr[{d}]);"]
                if op in (51,55):
                    lines.append(f"  s->r[{a}]=addr{i};")
            elif w >> 26 == 38 or (w & 0xfc0007ff) == 0x7c0001ae:
                src=f"s->r[{a}]" if a else "0u"
                if w >> 26 == 38:  # stb
                    imm=((w&0xffff)^0x8000)-0x8000
                    offset=f"(u32){imm}"
                else:  # stbx: RB is read even when it names r0.
                    offset=f"s->r[{(w>>11)&31}]"
                lines += [f"  u32 addr{i} = {src} + {offset};",
                          f"  u8 *ptr{i} = ppc_byte(s, addr{i}, PPC_WRITE);",
                          *simple_access_guard(pc, i),
                          f"  *ptr{i} = (u8)s->r[{d}];"]
            elif w >> 26 in (32, 33, 34, 35, 36, 37):
                op=w>>26
                update=op in (33,35,37)
                byte_load=op in (34,35)  # lbz / lbzu
                load=op in (32,33) or byte_load
                if update and (a==0 or (load and d==a)):
                    raise ValueError("invalid base register for update-form memory instruction")
                imm=((w&0xffff)^0x8000)-0x8000
                src=f"s->r[{a}]" if a else "0u"
                mode = "PPC_READ" if load else "PPC_WRITE"
                access = "ppc_byte" if byte_load else "ppc_word"
                lines += [f"  u32 addr{i} = {src} + (u32){imm};",
                          f"  u8 *ptr{i} = {access}(s, addr{i}, {mode});"]
                lines += simple_access_guard(pc, i)
                if byte_load:
                    lines.append(f"  s->r[{d}] = *ptr{i};")
                elif load:
                    lines.append(f"  s->r[{d}] = ppc_load_word(ptr{i});")
                else:
                    # For stwu r1,disp(r1), store the *old* r1 as the back chain.
                    lines.append(f"  ppc_store_word(ptr{i}, s->r[{d}]);")
                if update:
                    lines.append(f"  s->r[{a}] = addr{i};")
            elif (w & 0xfc0007fe) in (0x7c000378,0x7c000038,0x7c000078):
                b=(w>>11)&31
                op={0x378:"|",0x038:"&",0x078:"& ~"}[w & 0x7fe]
                lines.append(f"  s->r[{a}] = s->r[{d}] {op} s->r[{b}];")
                if w&1:
                    lines += [f"  u32 cr0_{i} = (s->r[{a}] & 0x80000000u ? 8u : s->r[{a}] ? 4u : 2u) | (s->xer >> 31);",
                              f"  s->cr = (s->cr & 0x0fffffffu) | (cr0_{i} << 28);"]
            elif w >> 26 in (12,13):
                imm=((w&0xffff)^0x8000)-0x8000
                lines += [f"  u32 lhs{i} = s->r[{a}];",
                          f"  u32 sum{i} = lhs{i} + (u32){imm};",
                          f"  s->xer = (s->xer & ~0x20000000u) | (sum{i} < lhs{i} ? 0x20000000u : 0u);",
                          f"  s->r[{d}] = sum{i};"]
                if w>>26==13:
                    lines += [f"  u32 cr0_{i} = (sum{i} & 0x80000000u ? 8u : sum{i} ? 4u : 2u) | (s->xer >> 31);",
                              f"  s->cr = (s->cr & 0x0fffffffu) | (cr0_{i} << 28);"]
            elif w >> 26 == 15:
                rhs=(w&0xffff)<<16
                src=f"s->r[{a}]" if a else "0u"
                lines.append(f"  s->r[{d}] = {src} + 0x{rhs:08x}u;")
            elif w >> 26 == 14:
                imm = ((w & 0xffff) ^ 0x8000) - 0x8000
                src = f"s->r[{a}]" if a else "0u"
                lines.append(f"  s->r[{d}] = {src} + (u32){imm};")
            else:
                raise ValueError(f"unsupported opcode at {pc:08x}")
        terminal_label=len(work)
        if terminal_label in labels:
            lines.append(f"L_{terminal_label}: ;")
        if checkpoint and not returns:
            bodies[start] = lines + ["  return 1; /* checkpoint, not guest return */"]
        elif terminal_label in local_sites:
            bodies[start] = lines + local_dispatch(terminal_label)
        elif insns[-1] == BCTR:
            dynamic.add(start)
            bodies[start] = lines + ["  if (s->lr != expected) return -1;",
                                     "  return dispatch_known(s, s->ctr, depth);"]
        else:
            bodies[start] = lines + ["  return s->lr == expected ? 0 : -1;"]
        edges[start] = targets
    if used_linked!=set(linked):
        raise ValueError("unused linked indirect call site")
    if used_local!=set(local_table):
        raise ValueError("unused local indirect jump site")
    if used_blocked!=blocked:
        raise ValueError("unused blocked direct-call site")
    if used_stops!=stops:
        raise ValueError("unused checkpoint stop address")
    if used_skips!=skips:
        raise ValueError("unused checkpoint skip address")
    if used_indirect_hooks!=set(indirect_hooks):
        raise ValueError("unused bounded indirect call binding")
    if used_hooks!=set(hooks):
        raise ValueError("unused checkpoint import binding")
    seen, active = set(), set()
    def visit(addr):
        if addr in active:
            raise ValueError("recursive calls are unsupported")
        if addr not in seen:
            active.add(addr)
            for target in edges[addr]:
                visit(target)
            active.remove(addr)
            seen.add(addr)
    for addr in bodies:
        visit(addr)
    reachable = set()
    todo = [entry]
    while todo:
        addr = todo.pop()
        if addr not in reachable:
            reachable.add(addr)
            todo.extend(edges[addr])
    needs_dispatch = bool(dynamic & reachable)
    if needs_dispatch:
        # Only known guest function *entries* can become native C calls.
        reachable.update(bodies)
    out = ['#include "ppc_state.h"']
    if checkpoint_diagnostics:
        out.append("extern void guest_checkpoint_diagnostic(u32 pc, const char *category, int status);")
    if used_hooks or used_indirect_hooks:
        out.append("extern int guest_import(State *s, u32 id);")
    out += [f"static int f_{addr:08x}(State *s, u32 depth);" for addr in sorted(reachable)]
    if needs_dispatch:
        out += ["static int dispatch_known(State *s, u32 target, u32 depth) {",
                "  if (depth >= 32u) return -4;",
                "  switch (target & 0xfffffffcu) {"]
        out += [f"  case 0x{addr:08x}u: return f_{addr:08x}(s, depth+1u);"
                for addr in sorted(reachable)]
        out += ["  default: return -3;", "  }", "}"]
    for addr in sorted(reachable):
        out += [f"static int f_{addr:08x}(State *s, u32 depth) {{", *bodies[addr], "}"]
    out += [f"int guest_calls(State *s) {{ return s && ppc_valid_map(s) ? f_{entry:08x}(s, 0) : -1; }}"]
    return "\n".join(out) + "\n"
