// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.default

import org.llvm.mlir.scalalib.capi.ir.{given_LocationApi, Context, Location, LocationApi}

import java.lang.foreign.Arena
import spec2stim.hdl.Parameter
import spec2stim.hdl.HWInterface
import spec2stim.hdl.DVInterface
import org.llvm.mlir.scalalib.capi.ir.Block
import spec2stim.hdl.reftpe.{Const, Node, Propagated, Referable}
import spec2stim.hdl.valuetpe.Data
import spec2stim.hdl.ConstructorApi
import spec2stim.hdl.InstanceContext
import javax.naming.NameNotFoundException

private inline def locate(
  using Arena,
  Context,
  sourcecode.File,
  sourcecode.Line
): Location =
  summon[LocationApi].locationFileLineColGet(
    summon[sourcecode.File].value,
    summon[sourcecode.Line].value,
    0
  )

private inline def valName(
  using sourcecode.Name.Machine,
  InstanceContext
): String = summon[sourcecode.Name.Machine].value match
  case actualName if !sourcecode.Util.isSyntheticName(actualName) => actualName
  case _                                                          => s"_GEN_${summon[InstanceContext].anonSignalCounter.inc()}"

private inline def bundleFieldName(
  using sourcecode.Name.Machine
): String = summon[sourcecode.Name.Machine].value match
  case actualName if !sourcecode.Util.isSyntheticName(actualName) => actualName
  case anonName                                                   => throw NameNotFoundException(s"Cannot find name for BundleField ${anonName}")

private[spec2stim] def propagate[R <: Referable[?], RET <: Data](
  source:   R,
  tpe:      RET,
  refValue: org.llvm.mlir.scalalib.capi.ir.Value
): Propagated[R, RET] =
  val result = source match
    case _: Const[?] =>
      new Const[RET]:
        val _tpe   = tpe
        val _refer = refValue
    case _ =>
      new Node[RET]:
        val _tpe   = tpe
        val _refer = refValue
  result.asInstanceOf[Propagated[R, RET]]
