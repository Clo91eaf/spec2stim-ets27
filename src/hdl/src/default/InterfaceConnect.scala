// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2026 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.default

import spec2stim.hdl.*
import spec2stim.hdl.reftpe.{Interface, Readable, Referable}
import spec2stim.hdl.valuetpe.*

import org.llvm.mlir.scalalib.capi.ir.{Block, Context, given}

import java.lang.foreign.Arena

private def bulkShape(x: Readable[?]): Data = x match
  case iface: Interface[?] => iface.getType
  case r:     Referable[?] => r.getType
  case other =>
    throw ConnectException(s"unsupported connect endpoint representation: ${other.getClass.getName}")

private def bulkFieldRef(
  x:    Readable[?],
  idx:  Int,
  name: String
)(
  using Arena,
  Block,
  Context,
  TypeImpl,
  sourcecode.File,
  sourcecode.Line
): Referable[Data] = x match
  case iface: Interface[?] => iface.portRef(idx)
  case r:     Referable[?] => r.subRef(name)
  case other =>
    throw ConnectException(s"unsupported connect endpoint representation: ${other.getClass.getName}")

private[spec2stim] def bulkConnect(
  sink: Readable[?],
  src:  Readable[?],
  dir:  ConnDir
)(
  using Arena,
  Context,
  Block,
  TypeImpl,
  sourcecode.File,
  sourcecode.Line
): Unit =
  val opName  = dir match
    case ConnDir.Bi      => ":<>="
    case ConnDir.Aligned => ":<="
    case ConnDir.Flipped => ":>="
  val sinkTpe = bulkShape(sink)
  val srcTpe  = bulkShape(src)
  val fields  = sinkTpe.asInstanceOf[Aggregate].elements.zipWithIndex

  def effectiveDir(isFlipped: Boolean): ConnDir =
    if !isFlipped then dir
    else
      dir match
        case ConnDir.Bi      => ConnDir.Bi
        case ConnDir.Aligned => ConnDir.Flipped
        case ConnDir.Flipped => ConnDir.Aligned

  checkConnectable(sinkTpe, srcTpe, opName)

  fields.foreach: (f, idx) =>
    val sinkF = bulkFieldRef(sink, idx, f.name)
    val srcF  = bulkFieldRef(src, idx, f.name)
    if f.isFlipped then connect(srcF, sinkF, effectiveDir(true))
    else connect(sinkF, srcF, dir)
