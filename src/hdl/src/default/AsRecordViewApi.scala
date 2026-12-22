// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: 2025 Jiuyang Liu <liu@jiuyang.me>
package spec2stim.hdl.default

import spec2stim.hdl.*
import spec2stim.hdl.default.{*, given}
import spec2stim.hdl.reftpe.{Propagated, Referable}
import spec2stim.hdl.valuetpe.{Bundle, ProbeBundle, ProbeRecord, Record}

given [B <: Bundle]: AsRecordView[B] with
  extension [R <: Referable[B]](ref: R)
    def asRecord: Propagated[R, Record] =
      val view = new Record {}
      view._elements ++= ref.getType._elements
      view.instantiating = false
      propagate[R, Record](ref, view, ref._refer)

given [B <: ProbeBundle]: AsProbeRecordView[B] with
  extension [R <: Referable[B]](ref: R)
    def asRecord: Propagated[R, ProbeRecord] =
      val view = new ProbeRecord {}
      view._elements ++= ref.getType._elements
      view.instantiating = false
      propagate[R, ProbeRecord](ref, view, ref._refer)
