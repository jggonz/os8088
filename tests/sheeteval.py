#!/usr/bin/env python3
"""What SHEET's evaluator ANSWERS, checked by the host (SPEC.md 81.49).

    make && python3 tests/sheeteval.py

tests/sheetfin.py holds the financial family and tests/sheetdec.py the
Normal-format round trip; this row is for the evaluator itself - the parse
and the value, whatever function or operator is involved - and it is where a
parity gap goes when it is closed. sheetfin.py's shape exactly: the host
authors SYLK formulas with a WRONG cached value (-999), SHEET opens the file,
recomputes, and saves SYLK, and the host reads the values back. SYLK and not
Normal, because SHEET's BIFF writer cannot carry a string literal and half
of these have one.

WHAT IT HOLDS TODAY:

  CHOOSE (81.49) was an INTEGER function, parsed beside MOD and FACT: every
  value through sh_parg as a word, the answer through sh_acc_int. So
  =CHOOSE(2,1.5,2.5) answered 2 and a text value answered 0. It returns the
  value it picked now - fractions, text, an error - and steps over the
  arguments after it rather than evaluating them.

  sh_skipargs COUNTED THE PARENTHESES INSIDE A QUOTED STRING, so the ')' in
  =1+ISERROR(FOO("a)"))*10 closed FOO early and the formula lost its tail.
  It is the routine CHOOSE now steps over its tail with, and every refusal
  path used it already. Only a case that CONTINUES after the skip could see
  it: with the quote handling taken out, that one failed and
  =CHOOSE(1,"a","b)") still answered "a", because the parser stopped
  quietly at the stray characters the bad skip left.

  THAT QUIET STOP (81.50): =1+2 3 answered 3 and =A1 * ( A2 - 1 ) answered
  2. What is left over after the parse is #VALUE! now, and spaces are
  dropped where a formula is stored, as Excel 2.1 drops them - except one
  between two operands, which is either Excel's intersection operator or a
  mistake the parse then refuses.

  THE LOGICAL VALUE (81.51): comparisons, the logical functions and a
  typed TRUE are TRUE and FALSE rather than 1 and 0, and fold over a
  reference the way Excel's do. SYLK quotes a logical exactly as it quotes
  the text "TRUE", so TYPE() is what tells them apart in this row, and D100
  sits below every case so that one of them evaluates it FRESH - the only
  order in which what the writeback PUBLISHES can differ from what it
  stores. The readers are tests/sheetbool.py's.

  A TOTAL OF TOTALS (81.52): a fold over formula cells that fold ranges of
  their own lost its own range to theirs - Excel 2.1d's EXPENSES.XLS found
  it. D101 and E101 are two SUMs below every case, so the case that totals
  them is what evaluates them first.

  IF with TEXT branches (81.10.10 found it) answered the else-branch's text
  for every condition. Kept here because this is the row it belongs to.

  A DEPTH REFUSAL WAS STORED AS THE VALUE (81.3). Parser depth is tested in
  bytes against task 0's stack, and the repaint Save As makes while its
  dialog closes runs inside the dialog's callback, deeper than any other
  paint: =ISERROR(SUM(1)) answered #VALUE! there on kern_mega, and four
  cases one level deeper on kern_big, and the writer saved what the paint
  had stored. Nothing stores a depth refusal now but sh_recalc_all, which
  every save runs at the writer's own depth.

  ...AND THEY FIT A PAINT NOW (81.3's lean evaluator). The five binary
  levels are one precedence-climbing loop, a function call's fold state is
  a record in the evaluator's bank rather than eleven words of task 0's
  stack, and the module door keeps no registers, so a nested call costs a
  few bytes where it cost 46. The five depth cases are read OFF THE GLASS
  at the open's ordinary paint and again after Save As's dialog has closed
  over them - #VALUE! there before, on both kernels - and the operator
  pairs below them are every precedence and associativity the loop decides,
  checked against the values Excel gives.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "unit"))
import os88marty as M                                       # noqa: E402
import os88sheetfmt as F                                     # noqa: E402
from os88mouse import Mouse                                  # noqa: E402
import dispcp                                                # noqa: E402
from harness import check, done                              # noqa: E402
import sheetfmt as SF                                        # noqa: E402
import sheetfin as FN                                        # noqa: E402
import glass                                                 # noqa: E402

WORK = "build/sheeteval"                # this row's own paths (WRITING-TESTS 5.5)
import os88build                                         # noqa: E402
DISK = os88build.at("build/sheeteval.img")        # the run's tree, so a soak lane finds it
WRONG = -999.0
# A4 is a LOGICAL constant - SYLK's quoted K, which SHEET reads as the logical
# since 81.51 - and A5 a label, for the fold rules below
VALUES = {(0, 0): 2.0, (1, 0): 7.0, (2, 0): 3.25, (3, 0): ('bool', True),
          (4, 0): 'lbl'}
# D100 is a COMPARISON below every case, so a case reaching down to it is
# what evaluates it first - the one order that shows what a fresh evaluation
# PUBLISHES to its caller, as against what it stores in the record. The
# writeback stored the logical and published a number, and only the screen
# (and a reference like this one) ever read the published one
LATE = (99, 3)
# ...and two SUMs below every case, which a case totals: a fold over formula
# cells that fold ranges of their own (81.52)
SUMS = {(100, 3): ('formula', 'SUM(A1:A3)', WRONG),
        (100, 4): ('formula', 'SUM(A1:A2)', WRONG)}
DIV0, VAL, NAME = ('err', '#DIV/0!'), ('err', '#VALUE!'), ('err', '#NAME?')
NUMERR = ('err', '#NUM!')
NA = ('err', '#N/A')
TR, FA = ('bool', True), ('bool', False)   # not T, F: F is the library

CASES = [
    # A DEPTH REFUSAL IS NEVER THE VALUE (81.3): Save As's release repaints
    # the sheet under the closing dialog from inside its own callback, ~64
    # bytes deeper than a paint from ui_task (74 on kern_mega, whose package
    # calls carry a catch frame each). These fitted every paint the row made
    # but that one, which stored #VALUE! and the writer saved it - the first
    # on kern_mega only, the rest on kern_big too. The writer recalculates
    # at its own, shallower depth now. FIRST, so that they sit in rows 1-5,
    # which every adapter's window shows and the dialog covers: a cell off
    # the glass is never painted, and these passed below it with the bug in
    ('ISERROR(SUM(1))',                   FA),
    ('ISERROR((SUM(1)))',                 FA),
    ('ISERROR(ABS(SUM(1)))',              FA),
    ('ISERROR(SUM(SUM(1)))',              FA),
    ('LEN(TEXT(SUM(1),"0"))',             1.0),     # #VALUE! on screen
                                                    # before 81.3's lean
                                                    # evaluator: it fitted
                                                    # the writer, not a paint
    # CHOOSE returns the VALUE it picked (81.49)
    ('CHOOSE(2,1.5,2.5)',                 2.5),
    ('CHOOSE(A1,A2,A3)',                  3.25),    # a fractional cell, picked
    ('CHOOSE(1,"a","b")',                 'a'),
    ('CHOOSE(2,"a","b")',                 'b'),
    ('CHOOSE(1,CHOOSE(2,"p","q"),"r")',   'q'),     # nested: nothing is banked
    ('CHOOSE(2,1,1/0)',                   DIV0),    # the CHOSEN error stands
    ('CHOOSE(1,1,1/0)',                   1.0),     # an unchosen one is skipped
    ('CHOOSE(4,1,2,3)',                   VAL),     # past the list: #VALUE!
    ('CHOOSE(0,1,2)',                     VAL),
    ('CHOOSE(2,1,2)*10',                  20.0),    # the tail after its ')'
    ('IF(A1>1,CHOOSE(1,"yes","no"),"x")', 'yes'),
    # a quoted ')' is not a parenthesis, before OR after the chosen value
    ('CHOOSE(1,"a","b)")',                'a'),
    ('CHOOSE(2,"x)","y")',                'y'),
    # ...and through an unknown function's refusal, where only a formula
    # that CONTINUES after the skip can tell a right one from a wrong one:
    # ISERROR alone answers 1 however the skip went, which is how the first
    # version of this case passed against the unfixed binary
    ('1+ISERROR(FOO("a)"))*10',           11.0),
    # the WHOLE formula is parsed, or it is #VALUE! (81.50) - these three
    # used to answer 3, 3 and 50, plausible numbers nobody would doubt
    ('1+2 3',                             VAL),     # NOT closed up into 1+23
    ('(1+2)3',                            VAL),
    ('50%',                               VAL),     # no % operator: an error,
                                                    # not half the answer
    # ...and spacing is not a mistake: dropped where it is stored, as Excel
    # 2.1 drops it. The first three answered 1, 2 and 0 before
    (' 1 + 2 ',                           3.0),
    ('A1 * ( A2 - 1 )',                   12.0),
    ('SUM (A1 : A3)',                     12.25),
    (' ( 1 + 2 ) * 3 ',                   9.0),
    ('SUM(A1:A3 A2:A3)',                  10.25),   # ...and a space that IS
    ('SUM(A1:A3  A2:A3)',                 10.25),   # an operator, Excel's
                                                    # intersection, survives
    ('" a  + "&"b "',                     ' a  + b '),  # a string keeps its
    # own - and only a double space, or one beside an operator, shows it:
    # every space in " a "&"b " sits between two operands and is kept anyway,
    # which is how that first version of this case passed with the quote
    # handling taken out
    # A LOGICAL VALUE (81.51): comparisons and the logical functions answer
    # TRUE and FALSE, not 1 and 0. SYLK quotes a logical exactly as it quotes
    # the text "TRUE" (Walden), so TYPE() - 4 for a logical, 1 for a number -
    # is what tells the three apart in this row
    ('1<2',                               TR),
    ('A1>5',                              FA),
    ('TYPE(1<2)',                         4.0),     # 1 before: a number
    ('TRUE',                              TR),       # bare: #NAME? before
    ('TYPE(FALSE)',                       4.0),
    ('NOT(A1>1)',                         FA),
    ('AND(A1>1,A2>1)',                    TR),
    ('OR(A1>5,A2>5)',                     TR),
    ('ISNUMBER(A1)',                      TR),
    ('ISNUMBER(1<2)',                     FA),       # a logical is no number
    ('ISLOGICAL(A1>1)',                   TR),       # FALSE for all, before
    ('EXACT("a","a")',                    TR),
    ('(1<2)+1',                           2.0),     # arithmetic on one is a
    ('-(1<2)',                            -1.0),    # number, as in Excel
    ('"x"&(1<2)',                         'xTRUE'),
    ('LEN(FALSE)',                        5.0),
    ('IF(A1>1,A1>5,0)',                   FA),       # IF's branch, whole
    # ...a logical CONSTANT (A4), and how the folds treat one
    ('A4',                                TR),
    ('TYPE(A4)',                          4.0),
    ('A4+1',                              2.0),
    ('SUM(A1:A4)',                        12.25),   # in a reference: skipped
    ('SUM(TRUE,1)',                       2.0),     # typed in: counted
    ('COUNT(A1:A4)',                      3.0),
    ('COUNTA(A1:A5)',                     5.0),
    ('AND(A1:A4)',                        TR),
    ('MATCH(TRUE,A1:A5,0)',               4.0),     # a logical key finds the
    ('MATCH(1,A4:A5,0)',                  NA),      # logical, and 1 does not
    ('TYPE(D100)',                        4.0),     # evaluates it fresh:
                                                    # see LATE. 1 before
    ('ISLOGICAL(D100)',                   TR),      # ...and this reads what
                                                    # that STORED - it passed
                                                    # with the bug in
    # A TOTAL OF TOTALS, evaluated before them: the nested SUM's range words
    # replaced this one's, and it answered D101 alone - 12.25 (81.52)
    ('SUM(D101:E101)',                    21.25),
    # a fold whose range ENDS ON A LABEL: the label's type was left standing
    ('SUM(A1:A5)',                        12.25),
    # COMPARISONS BY TYPE (81.53): text against text, case-insensitively, and
    # across types by Excel's ranking - every number below every text below
    # FALSE below TRUE; a blank is 0 to a number and "" to a text
    ('"a"="a"',                           TR),
    ('"a"="b"',                           FA),
    ('"a"="A"',                           TR),
    ('"b">"a"',                           TR),
    ('"ab"="a"&"b"',                      TR),      # & binds tighter, both
    ('"a"&"b"="ab"',                      TR),      # sides
    ('1<"a"',                             TR),
    ('"a"<1',                             FA),
    ('"10"=10',                           FA),
    ('TRUE>1',                            TR),
    ('TRUE=1',                            FA),
    ('FALSE<TRUE',                        TR),
    ('"z"<TRUE',                          TR),
    ('A5="lbl"',                          TR),
    ('A5="LBL"',                          TR),
    ('IF(A5="lbl",1,0)',                  1.0),
    ('A6=0',                              TR),      # blank, as a number
    ('A6=""',                             TR),      # ...and as a text
    ('A1=2',                              TR),
    ('"a"&("b"&"c")',                     'abc'),   # & inside &'s right side
    ('1<2<3',                             FA),      # left-associative:
    ('3>2>1',                             TR),      # TRUE against a number
    # TEXT() BY EXCEL'S CODES (81.55), through the engine the grid draws with:
    # it knew $ , 0 # . % and nothing else, so a date code answered the serial
    ('TEXT(DATE(1990,1,15),"m/d/yy")',    '1/15/90'),
    ('TEXT(DATE(1990,1,15),"d-mmm-yy")',  '15-Jan-90'),
    ('TEXT(DATE(1990,1,15),"mmm-yy")',    'Jan-90'),
    ('TEXT(DATE(1990,1,15),"dddd, mmmm d, yyyy")', 'Monday, January 15, 1990'),
    ('TEXT(TIME(18,0,5),"h:mm:ss")',      '18:00:05'),
    ('TEXT(TIME(9,5,0),"hh:mm")',         '09:05'),
    ('TEXT(TIME(10,7,0),"h:m")',          '10:7'),      # m after h: minutes
    ('TEXT(TIME(13,30,0),"h:mm AM/PM")',  '1:30 PM'),
    ('TEXT(TIME(0,15,0),"h:mm AM/PM")',   '12:15 AM'),
    ('TEXT(1234.567,"#,##0.00")',         '1,234.57'),
    ('TEXT(0.5,"#,##0.00")',              '0.50'),
    ('TEXT(1.5,"0")',                     '2'),
    ('TEXT(0.256,"0.00%")',               '25.60%'),
    ('TEXT(12345.678,"0.00E+00")',        '1.23E+04'),
    ('TEXT(0.000123,"0.00E+00")',         '1.23E-04'),
    ('TEXT(-9.996,"0.00E+00")',           '-1.00E+01'), # rounds up a place
    ('TEXT(5,"General")',                 '5'),
    ('TEXT(5,"abc")',                     'abc'),       # no placeholder: text
    # IF keeps a text branch (81.10.10)
    ('IF(A1>1,"big","small")',            'big'),
    ('IF(A1>5,"big","small")',            'small'),
    # LAST, so that D100 and the two SUMs stay below every case that
    # reaches them first (see LATE)
    # PRECEDENCE CLIMBING (81.3): one loop decides every pair of operators
    # now, where five routines each decided one level. Every pair, both
    # ways round, and each associativity, by the values Excel gives
    ('2+3*4',                             14.0),
    ('2*3+4',                             10.0),
    ('(2+3)*4',                           20.0),
    ('2-3*4',                             -10.0),
    ('2+3^2*2',                           20.0),
    ('4/2^2',                             1.0),
    ('10-4-3',                            3.0),     # left-associative
    ('24/4/2',                            3.0),
    ('10/2*5',                            25.0),
    ('3-2-1=0',                           TR),
    ('2^3^2',                             512.0),   # RIGHT-associative
    ('2*3^2',                             18.0),
    ('2^3*2',                             16.0),
    ('-2^2',                              4.0),     # unary minus binds
    ('-2^0.5',                            NUMERR),  # tighter than ^: (-2)^.5
    ('2^-1',                              0.5),
    ('A1^-A1',                            0.25),
    ('2*-3',                              -6.0),
    ('--3',                               3.0),
    ('1--1',                              2.0),
    ('-A1*2',                             -4.0),
    ('1+2&3',                             '33'),    # & is looser than +
    ('"a"&2*3',                           'a6'),
    ('2&3+1',                             '24'),
    ('"a"&"b"&"c"',                       'abc'),
    ('1&2="12"',                          TR),      # ...and tighter than =
    ('"1"&"2"="12"',                      TR),
    ('1+1=2',                             TR),
    ('2*3>5',                             TR),
    ('1+2<2+2',                           TR),
    ('3=1+2',                             TR),
    ('1<>2',                              TR),
    ('2<=2',                              TR),
    ('3>=4',                              FA),
    ('1<2=TRUE',                          TR),
    ('1/0+1',                             DIV0),
    # a lone reference that does not start a range resumes the loop with
    # itself as the left operand, at every level from ^ out (81.22.2)
    ('SUM(A1^2)',                         4.0),
    ('SUM(A1*2+1,A2)',                    12.0),
    ('SUM(A1+A2*2)',                      16.0),
    # the bank sh_pfunc's records share with the strings (81.3): eight
    # nested calls, and six banked strings under three live ones
    ('ABS(ABS(ABS(ABS(ABS(ABS(ABS(ABS(-1))))))))', 1.0),
    ('SUM(SUM(SUM(SUM(SUM(SUM(1))))))',   1.0),
    ('LEN(TRIM(LOWER("a"&("b"&("c"&("d"&("e"&("f"&"g"))))))))', 7.0),
]
COL = 2
DEEP = 5                                # the five depth cases, rows 1-5
SHOWN = ['FALSE', 'FALSE', 'FALSE', 'FALSE', '1']


def build_disk():
    os.makedirs(WORK, exist_ok=True)
    cells = dict(VALUES)
    for i, (expr, _) in enumerate(CASES):
        cells[(i, COL)] = ('formula', expr, WRONG)
    cells[LATE] = ('formula', '1<2', WRONG)
    cells.update(SUMS)
    src = os.path.join(WORK, "SHIN.SLK")
    open(src, "wb").write(F.write_sylk(cells))
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", DISK,
                    "--size", "360", "APPS:build/sheet.o88", "APPS:" + src],
                   check=True, stdout=subprocess.DEVNULL)


def agrees(want, got):
    if isinstance(got, tuple) and got and got[0] == 'formula':
        got = got[2]
    if isinstance(want, float):
        return (isinstance(got, float)
                and abs(got - want) <= 1e-9 * max(1.0, abs(want)))
    return got == want


def main():
    os.chdir(os.path.join(HERE, ".."))
    build_disk()
    with M.launch(SF.SYS, apps=DISK, machine=SF.MACHINE,
                  boot=False) as m:
        m.run()                         # SOAK-SPEED 12: the boot is
        M.kernel_up(m)                  # gated on state, no settle
        mo = Mouse(marty=m)
        dispcp.open_drive(m, mo, lambda n: m.sym(n), M.settle, letter="B")
        M.ui_done(m)                    # SOAK-SPEED 4: no pixel read next
        SF.open_apps(m, mo)
        M.settle(m)
        table = glass.glyphs(m)
        SF.open_shin(m, mo)
        M.settle(m, limit=180)
        shown = {}

        def look(tag):
            """what the five depth cases SHOW (81.3): the pointer off the
            grid, then C1:C5 read off the glass"""
            mo.to(634, 180)
            M.settle(m)
            w, h, rows = m.vram("cga")
            M.write_png(os.path.join(WORK, tag + ".png"), w, h, rows)
            g = glass.grid(w, h, rows)
            if not g or len(g[0]) <= DEEP or len(g[1]) <= COL + 1:
                shown[tag] = None
                return
            ys, xs = g
            shown[tag] = [glass.cell_text(rows, (xs[COL], ys[r], xs[COL + 1],
                                                 ys[r + 1]), table, xs, ys)
                          for r in range(DEEP)]

        look("1-open")
        SF.menu(m, mo, SF.FILE_MENU[0], SF.FILE_MENU[1], SF.SAVE_AS[0], SF.SAVE_AS[1])
        M.ui_done(m)                    # SOAK-SPEED 4: every step of
        mo.click(*SF.fdlg_xy(m, SF.FMT_ROW['slk']))
        M.ui_done(m)                    # the save is aimed off the
        mo.click(*SF.fdlg_okxy(m))
        M.ui_done(m)                    # kernel's window record
        mo.click(*SF.save_button(m))
        vol = FN.wait_for(m, 'SHIN.SLK')
        raw = vol.read('SHIN.SLK') if 'SHIN.SLK' in vol.names() else b''
        look("2-saved")                 # the dialog closed over C1:C5
    for tag in ("1-open", "2-saved"):
        check(shown.get(tag) == SHOWN,
              "the depth cases show their values on the glass (%s)" % tag,
              "C1:C5 read %r, not %r" % (shown.get(tag), SHOWN))
    check(bool(raw), "SHIN.SLK written back", "no SHIN.SLK after Save As SYLK")
    got = F.read_sylk(raw) if raw else {}
    for i, (expr, want) in enumerate(CASES):
        g = got.get((i, COL))
        check(agrees(want, g), "=%s" % expr,
              "SHEET answers %r, the host expects %r"
              % (g[2] if isinstance(g, tuple) else g, want))
    # what was STORED, read back from the saved text: the spacing gone, the
    # quoted spaces and the one mistaken space kept
    for expr, text in (('1+2 3', '1+2 3'), (' 1 + 2 ', '1+2'),
                       (' ( 1 + 2 ) * 3 ', '(1+2)*3'),   # SYLK saves a
                       # reference as R1C1, so this one has none
                       ('" a  + "&"b "', '" a  + "&"b "')):
        g = got.get(([e for e, _ in CASES].index(expr), COL))
        t = g[1] if isinstance(g, tuple) else None
        check(t == text, "=%s is stored =%s" % (expr, text),
              "saved as %r" % (t,))
    done("sheeteval")


if __name__ == "__main__":
    main()
