"""Whether code put beside a line belongs to it (`definitions.py`).

The sixth review (2026-12-24) mended the first of two places and put a function of its own under the second. That
counted as a change of the second, and the gate opened over a live Critical.
"""
import time

import pytest

from verdict_mcp.definitions import begins_one, belongs, defines


@pytest.mark.parametrize("line", [
    "def total(items):", "    async def total(self):", "class Cart:", "class Cart(Base):", "def self.total(items)",
    "defp fee(items) do", "sub total {", "export function total(items) {", "export default async function* total() {",
    "export class Cart {", "abstract class Cart {", "export const total = (items) => items.length",
    "const total = async (a, b): Promise<number> => {", "let total = items => items.length",
    "var total = function (a) {", "export const pick = <T>(a: T) => a", "module.exports.total = (a) => a",
    "exports.total = function (a) {", "func (c *Cart) Total() int {", "func Total(items []Item) int {",
    "type Cart struct {", "type Cart = {", "pub fn total(items: &[Item]) -> i64 {", "pub(crate) async fn total() {",
    "impl<T> Total for Cart<T> {", "public int Total(List<Item> items)",
    "  private static async Task<int> Fee(Order o)", "  public Cart(Db db) {", "@Override public int total() {",
    "int total(Cart cart) {", "  total(items) {", "  Future<int> total() async {",
    "std::vector<int> total(const Cart& cart) {", "fun total(): Int = 1", "record Line(int price);", "total() {",
    "namespace Shop {", "interface Priced {", "local function total(items)", "enum Kind { A, B }",
    "mutating func add() {"])
def test_a_line_that_begins_a_definition(line):
    assert defines(line)


@pytest.mark.parametrize("line", [
    "", "    return total(items)", "total(items)", "    total = sum(items)", "    if (paid) {",
    "    } else if (paid) {", "    else if (paid) {", "  for (const a of items) {", "  while (total(a) > 1) {",
    "  switch (kind(a)) {", "    async with db.begin():", "    async for item in rows(cart):",
    "  await charge(cart);", "  return pay({", "  throw new Error(fail(a)) {", "  const paid = total(items);",
    "  let paid = 0;", "  final int paid = total(cart);", "  static int[] fees = {fee(1)};",
    "  items.forEach((a) => {", "  it('adds', () => {", "  setTimeout(function () {",
    "  router.get('/x', (req, res) => {", "class: total", "module: shop", "function = 1", "  type: 'module',",
    "definitely(a)", "classify(a)", "funcs = []", "  default: return fee(a)", "import total from './total'",
    "@app.get('/x')", "alter table orders enable row level security;", "x" * 2000 + "(a) {", "def " + "x" * 2000])
def test_a_line_that_begins_none(line):
    assert not defines(line)


def asks(text):
    """Whether the `+` lines of a text belong to its `>` lines."""
    rows = [(row[0], row[2:].rstrip()) for row in text.strip("\n").split("\n")]
    lines = [row for mark, row in rows if mark != "+"]
    cited = [n for n, mark in enumerate((mark for mark, _row in rows if mark != "+"), 1) if mark == ">"]
    after = next(n for n, (mark, _row) in enumerate(rows) if mark == "+")
    return belongs(lines, [row for mark, row in rows if mark == "+"], after, cited[0], cited[-1])


OF_IT = {
    "a guard above it": """
. def total(items):
+     if not items:
+         return 0
>     return sum(items) - 1
""",
    "a line below it, and a function under that": """
. def pay(order):
>     charge(order)
+     record(order)
+
+
+ def refund(order):
+     charge(-order)
""",
    "a line after its loop": """
. def total(items):
.     for item in items:
>         paid += item
+     paid += FEE
.     return paid
""",
    "a function within it and its call, above": """
. def total(items):
+     def fee(item):
+         return item + 1
+     items = [fee(item) for item in items]
>     return sum(items)
""",
    "a guard under a head that is cited": """
> def total(items):
+     if not items:
+         return 0
.     return sum(items) - 1
""",
    "a function within a head that is cited": """
> def total(items):
+     def fee(item):
+         return item + 1
.     return sum(items) - 1
""",
    "a decorator on it": """
+ @login_required
> def total(items):
.     return sum(items) - 1
""",
    "a function and a decorator on it": """
+ def fee(item):
+     return item + 1
+
+
+ @app.get(
+     "/total",
+ )
> def total(items):
.     return sum(items) - 1
""",
    "a decorator under its first one": """
> @app.get("/total")
+ @login_required
. def total(items):
""",
    "an attribute on a method": """
. public class Cart
. {
+     [Authorize]
>     public int Total(int[] items)
.     {
""",
    "a line among those that are cited": """
. def total(items):
>     paid = 0
+     paid += FEE
>     return paid + sum(items)
""",
    "a line under a statement of no function": """
> FEE = 2
+ FEE *= 1
. RATE = 3
""",
    "a rule under a table": """
> create table orders (id int);
+ alter table orders enable row level security;
""",
    "a method in a class that is cited": """
> class Cart:
+     def clean(self):
+         raise ValueError
.     total = 0
""",
    "a statement under one in braces, its head over three lines": """
. export function total({
.   items,
. }) {
>   const paid = items.length
+   check(paid)
.   return paid
. }
""",
    "a branch after it": """
. int total(Cart cart) {
.   if (cart.empty) {
>     return 0;
.   }
+   else if (cart.closed) {
+     return cart.paid;
+   }
""",
    "a block that waits, above it": """
. async def pay(order):
+     async with lock(order):
+         check(order)
>     await charge(order)
"""}
NOT_OF_IT = {
    "a function under it": """
. def total(items):
>     return sum(items) - 1
+
+
+ def lines(items):
+     return len(items)
""",
    "a function with decorators under it": """
. def total(items):
>     return sum(items) - 1
+
+
+ @app.get("/lines")
+ @cached
+ def lines(items):
+     return len(items)
""",
    "a method under it": """
. class Cart:
.     def total(self):
>         return sum(self.items) - 1
+
+     @property
+     def lines(self):
+         return len(self.items)
""",
    "a statement under its function": """
. def total(items):
>     return sum(items) - 1
+
+ register(total)
""",
    "an attribute of its class": """
. class Cart:
.     def total(self):
>         return sum(self.items) - 1
+
+     rate = 3
""",
    "a function above a head that is cited": """
+ def lines(items):
+     return len(items)
+
+
> def total(items):
.     return sum(items) - 1
""",
    "a statement above a head that is cited": """
+ register(total)
> def total(items):
.     return sum(items) - 1
""",
    "a function within it, above": """
. def total(items):
+     def fee(item):
+         return item + 1
>     return sum(items) - 1
""",
    "a function under a function of one line": """
> export const total = (items) => items.length - 1
+ export const lines = (items) => items.length
""",
    "a statement under a function of one line": """
> export const total = (items) => items.length - 1
+ total.rate = 3
""",
    "a function in braces above one that is cited": """
+ function lines(items) {
+   return items.length
+ }
+
> function total(items) {
.   return items.length - 1
. }
""",
    "a method that ends in a word, above": """
. class Cart
+   def lines
+     items.size
+   end
+
>   attr_reader :total
""",
    "a function under a constant": """
> FEE = 2
+
+
+ def lines(items):
+     return len(items)
""",
    "a function among those that are cited": """
> def total(items):
>     return sum(items) - 1
+
+
+ def lines(items):
+     return len(items)
.
.
> def owed(items):
""",
    "a method under a whole one, whose first line is a comment": """
. class Cart:
>
>     def total(self):
>         return sum(self.items) - 1
+
+     def lines(self):
+         return len(self.items)
""",
    "a method above a whole one, whose first line is a comment": """
. class Cart:
>
+     def lines(self):
+         return len(self.items)
+
>     def total(self):
>         return sum(self.items) - 1
""",
    "a method under one whose head stands over four lines": """
.     public int Total(
.         int[] items
.     )
.     {
>         return items.Length - 1;
+     public int Lines;
"""}


@pytest.mark.parametrize("text, its", [*((text, True) for text in OF_IT.values()),
                                       *((text, False) for text in NOT_OF_IT.values())], ids=[*OF_IT, *NOT_OF_IT])
def test_what_is_put_beside_a_line_belongs_to_it_or_not(text, its):
    assert asks(text) is its


@pytest.mark.parametrize("put, one", [
    (["def fee(a):", "    return a"], True), (["", "@cached", "def fee(a):"], True), (["    def fee(a):"], False),
    (["register(a)", "def fee(a):"], False), (["@cached"], False), ([""], False)])
def test_whether_what_was_put_begins_with_a_definition(put, one):
    assert begins_one(put) is one
    assert begins_one(put, 4) is (one or put == ["    def fee(a):"])


def test_no_line_takes_long():
    began = time.monotonic()
    for line in ("a " * 499 + "(", "(" * 1000, "a(" * 500, "a()" * 333, "async " * 166 + "x", "const a: " + "b" * 990,
                 "public " * 140 + "(", "a, " * 333 + "{", "pub(" * 250, "exports.a: " * 90, "a(" + "a => " * 199):
        defines(line)
    assert time.monotonic() - began < 2
