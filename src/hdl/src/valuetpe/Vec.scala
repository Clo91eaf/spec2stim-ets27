// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.valuetpe

import spec2stim.hdl.TypeImpl
import org.llvm.mlir.scalalib.capi.ir.{Context, Type}

import java.lang.foreign.Arena

trait Vec[E <: Data] extends Connectable:
  private[spec2stim] val _elementType: E
  private[spec2stim] val _count:       Int

  def elementType = _elementType

  def count(
    using Arena,
    Context,
    TypeImpl
  ): Int = this.countImpl

  def toMlirType(
    using Arena,
    Context,
    TypeImpl
  ): Type = this.toMlirTypeImpl
