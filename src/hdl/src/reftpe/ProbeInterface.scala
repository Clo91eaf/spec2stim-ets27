// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.reftpe

import spec2stim.hdl.{DVInterface, TypeImpl}
import org.llvm.mlir.scalalib.capi.ir.Value

import java.lang.foreign.Arena

abstract class ProbeInterface[T <: DVInterface[?, ?]] extends Referable[T], Writable[T]:
  private[spec2stim] val _tpe:   T
  private[spec2stim] val _refer: Value
  def refer(
    using Arena,
    TypeImpl
  ): Value = this.referImpl
