// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.magic

import spec2stim.hdl.reftpe.Ref
import spec2stim.hdl.valuetpe.Data
import spec2stim.hdl.TypeImpl
import org.llvm.circt.scalalib.dialect.firrtl.operation.Module as CirctModule
import org.llvm.mlir.scalalib.capi.ir.{Block, Context, Operation, Type, Value}

import java.lang.foreign.Arena
import scala.language.dynamics

/** Due to Scala not allowing deferred macro call(calling user defined macro from outer macro). Any implementation to
  * [[DynamicSubfield]] should make sure the dynamic access is to a val that has a return type of
  * [[spec2stim.hdl.valuetpe.BundleField BundleField]]. For now jiuyang cannot come up with better solution to let
  * user define their own macro, however they can still implement their own [[spec2stim.hdl.valuetpe.Bundle Bundle]].
  */
trait DynamicSubfield:
  def getRefViaFieldValName[E <: Data](
    refer:        Value,
    fieldValName: String
  )(
    using Arena,
    Block,
    Context,
    sourcecode.File,
    sourcecode.Line
  )(
    using TypeImpl
  ): Ref[E]

  def getOptionRefViaFieldValName[E <: Data](
    refer:        Value,
    fieldValName: String
  )(
    using Arena,
    Block,
    Context,
    sourcecode.File,
    sourcecode.Line
  )(
    using TypeImpl
  ): Option[Ref[E]]

trait UntypedDynamicSubfield:
  def getUntypedRefViaFieldValName(
    refer:        Value,
    fieldValName: String
  )(
    using Arena,
    Block,
    Context,
    sourcecode.File,
    sourcecode.Line
  )(
    using TypeImpl
  ): Ref[Data]
