// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2026 Jianhao Ye <clo91eaf@qq.com>
package spec2stim.hdl.ltltpe

import spec2stim.hdl.*
import spec2stim.hdl.reftpe.Referable
import spec2stim.hdl.valuetpe.*
import org.llvm.circt.scalalib.capi.dialect.firrtl.FirrtlEventControl
import org.llvm.mlir.scalalib.capi.ir.{Context, Type, Value}

import java.lang.foreign.Arena

case class ClockEvent(edge: FirrtlEventControl, clock: Referable[Clock]):
  def apply[T](
    body: ClockEvent ?=> T
  ): T = body(
    using this
  )

/** The SVA sequence, the inner bool indicate: match success or match failed. */
trait Sequence:
  private[spec2stim] val _refer: Value

  def refer(
    using Arena,
    TypeImpl
  ): Value = this.referImpl

  def toMlirType(
    using Arena,
    Context,
    TypeImpl
  ): Type = this.toMlirTypeImpl
