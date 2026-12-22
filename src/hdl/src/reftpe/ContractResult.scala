// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2026 Jianhao Ye <clo91eaf@qq.com>
package spec2stim.hdl.reftpe

import spec2stim.hdl.TypeImpl
import spec2stim.hdl.valuetpe.*
import org.llvm.mlir.scalalib.capi.ir.Value

import java.lang.foreign.Arena

private[spec2stim] final class ContractResult[T <: Data](
  tpe:      T,
  refValue: Value)
    extends Referable[T]:
  private[spec2stim] val _tpe:   T     = tpe
  private[spec2stim] val _refer: Value = refValue

  def refer(
    using Arena,
    TypeImpl
  ): Value = _refer
