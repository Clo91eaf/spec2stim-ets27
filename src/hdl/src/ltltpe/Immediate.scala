// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2026 Jianhao Ye <clo91eaf@qq.com>
package spec2stim.hdl.ltltpe

import spec2stim.hdl.*

import org.llvm.mlir.scalalib.capi.ir.{Context, Type, Value}

import java.lang.foreign.Arena

/** A clock-less immediate boolean expression. */
trait Immediate:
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
