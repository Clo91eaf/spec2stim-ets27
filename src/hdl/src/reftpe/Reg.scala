// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.reftpe

import spec2stim.hdl.TypeImpl
import spec2stim.hdl.valuetpe.*
import org.llvm.mlir.scalalib.capi.ir.{Operation, Value, given}

import java.lang.foreign.Arena

abstract class Reg[T <: Data] extends Referable[T], Writable[T]:
  private[spec2stim] val _tpe:   T
  private[spec2stim] val _refer: Value

  def operation(
    using Arena
  ): Operation = _refer.opResultGetOwner

  def refer(
    using Arena,
    TypeImpl
  ): Value = this.referImpl
