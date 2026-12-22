// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.reftpe

import spec2stim.hdl.TypeImpl
import spec2stim.hdl.valuetpe.Data
import org.llvm.mlir.scalalib.capi.ir.Operation
import spec2stim.hdl.HWInterface
import spec2stim.hdl.DVInterface

abstract class Instance[IOTpe <: HWInterface[?], ProbeTpe <: DVInterface[?, ?]]:
  private[spec2stim] val _ioTpe:     IOTpe
  private[spec2stim] val _probeTpe:  ProbeTpe
  private[spec2stim] val _operation: Operation

  private[spec2stim] val _io:        Interface[IOTpe]
  private[spec2stim] val _probeWire: Wire[ProbeTpe]

  def operation(
    using TypeImpl
  ): Operation = this.operationImpl

  def io: Interface[IOTpe] = _io

  def probe(
    using TypeImpl
  ): Wire[ProbeTpe] = this.probeImpl[ProbeTpe]
