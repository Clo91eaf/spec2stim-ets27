// SPDX-License-Identifier: Apache-2.0
package sirbench

import scala.quoted.*

/** No property DSL ablation: only Gen(target, label) from ordinary Scala; the Spec2Stim property templates are rejected. */
object GenControl:
  inline def scalaGen(inline body: Unit): Unit = ${ checked('body) }

  private def checked(body: Expr[Unit])(using Quotes): Expr[Unit] =
    import quotes.reflect.*
    object Check extends TreeTraverser:
      override def traverseTree(t: Tree)(owner: Symbol): Unit =
        t match
          case x @ (_: Select | _: Ident) if x.symbol != Symbol.noSymbol =>
            val n = x.symbol.fullName.replace("$", "")
            if n.endsWith(".Cover") ||
                n.matches("spec2stim\\.(Dsl|Gen)\\.(goal|goals|cross|sweep|forRange|onlyIf)") then
              report.error("Register cover goals through Gen(target, label).", x.pos)
          case _ => ()
        super.traverseTree(t)(owner)
    Check.traverseTree(body.asTerm)(Symbol.spliceOwner)
    body
