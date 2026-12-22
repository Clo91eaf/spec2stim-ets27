// SPDX-License-Identifier: Apache-2.0
package spec2stim

import spec2stim.hdl.*
import spec2stim.hdl.default.{*, given}
import spec2stim.hdl.ltltpe.*
import spec2stim.hdl.reftpe.*
import spec2stim.hdl.valuetpe.*
import org.llvm.mlir.scalalib.capi.ir.{Block, Context}

import java.lang.foreign.Arena

object Gen:
  export StimulusGenerator.elaborate
  export Dsl.*

  def apply(
    goal:  Referable[Bool] | Sequence | Property,
    label: String
  )(
    using ClockEvent
  )(
    using Arena,
    Context,
    Block,
    sourcecode.File,
    sourcecode.Line,
    sourcecode.Name.Machine,
    InstanceContext
  ): Unit =
    val property = goal match
      case b: Referable[Bool @unchecked] => b.S
      case s: Sequence                   => s
      case p: Property                   => p
    Cover(property, label)
