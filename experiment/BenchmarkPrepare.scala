// SPDX-License-Identifier: Apache-2.0
package spec2stim

object BenchmarkPrepare:
  def main(args: Array[String]): Unit =
    val work = os.Path(args.head, os.pwd)
    val timing = MonitorTiming("clock", "sir_reset_n", true, "observe", 64)
    StimulusGenerator.open(work / "lowered", work).prepare(args.tail.toSet, timing)
