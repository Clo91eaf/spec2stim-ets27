// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.default

import spec2stim.hdl.*
import spec2stim.hdl.default.{*, given}
import spec2stim.hdl.magic.UntypedDynamicSubfield
import spec2stim.hdl.reftpe.{Const, Node, Propagated, Ref, Referable}
import spec2stim.hdl.valuetpe.{Bits, Data, ProbeRecord, Record}

import org.llvm.circt.scalalib.capi.dialect.firrtl.{*, given}
import org.llvm.circt.scalalib.dialect.firrtl.operation.{given_BitCastApi, given_NodeApi, BitCast, BitCastApi, NodeApi}
import org.llvm.mlir.scalalib.capi.ir.{*, given}

import java.lang.foreign.Arena

given [T <: Record | ProbeRecord]: RecordApi[T] with
  extension [R <: Referable[T]](ref: R)
    def asBits(
      using Arena,
      Context,
      Block,
      sourcecode.File,
      sourcecode.Line,
      sourcecode.Name.Machine,
      InstanceContext
    ): Propagated[R, Bits] =
      val bitcastOp = summon[BitCastApi].op(
        input = ref.refer,
        tpe = Bits(ref.refer.getType.getBitWidth(true).toInt).toMlirType,
        location = locate
      )
      bitcastOp.operation.appendToBlock()
      val tpe       = new Bits:
        private[spec2stim] val _width = bitcastOp.operation.getResult(0).getType.getBitWidth(true).toInt
      propagate[R, Bits](ref, tpe, bitcastOp.operation.getResult(0))

    def field[T <: Data](
      fieldName: String
    )(
      using Arena,
      Block,
      Context,
      sourcecode.File,
      sourcecode.Line
    ): Ref[T] = ref._tpe.getUntypedRefViaFieldValName(ref.refer, fieldName).asInstanceOf[Ref[T]]

end given
