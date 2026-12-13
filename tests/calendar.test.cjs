const {test} = require("node:test");
const assert = require("node:assert/strict");
const {weeklySchedule} = require("../web/calendar.js");

const a = {instalments:52, instalment:1095};
const b = {instalments:50, instalment:685};

test("Sample A goes from four to five Mondays without changing the weekly payment", () => {
  const [feb, mar] = weeklySchedule("2027-02-01", a, 4500);
  assert.deepEqual(feb.days, [1, 8, 15, 22]);
  assert.deepEqual(mar.days, [1, 8, 15, 22, 29]);
  assert.equal(feb.balance, 120);
  assert.equal(mar.balance, -975);
  assert.equal(mar.firstShort, 29);
  assert.equal(feb.firstShort, undefined);
});

test("Sample B reverses the order and never carries money between months", () => {
  const [mar, apr] = weeklySchedule("2027-03-01", b, 3000);
  assert.equal(mar.balance, -425);
  assert.equal(apr.balance, 260);
  assert.equal(apr.firstShort, undefined);
  assert.deepEqual(apr.days, [5, 12, 19, 26]);
});

test("A new year and leap day preserve the day of the week and partial months", () => {
  const [dec, jan, feb, mar] = weeklySchedule("2023-12-28", {instalment:100, instalments:11}, 200);
  assert.deepEqual(dec.days, [28]);
  assert.equal(jan.name, "January 2024");
  assert.equal(jan.firstShort, 18);
  assert.deepEqual(feb.days, [1, 8, 15, 22, 29]);
  assert.deepEqual(mar.days, [7]);
});

test("Exact and zero budgets are distinct", () => {
  const exact = weeklySchedule("2027-02-01", a, 4380)[0];
  assert.equal(exact.balance, 0);
  assert.equal(exact.firstShort, undefined);
  assert.equal(weeklySchedule("2027-02-01", a, 0)[0].firstShort, 1);
});

test("Invalid and out-of-range calendar dates never produce a projected payment", () => {
  for (const date of ["", "1999-12-31", "2100-01-01", "2027-02-29", "2028-04-31", "2027-13-01", "wrong"]) {
    assert.deepEqual(weeklySchedule(date, a, 4500), []);
  }
});

test("A full term always reconciles, including starts late in a month", () => {
  for (const date of ["2000-01-01", "2027-01-30", "2028-02-29", "2099-12-31"]) {
    for (const loan of [a,b]) {
      const months = weeklySchedule(date, loan, 1000);
      assert(months.every(m => m.days.length >= 1 && m.days.length <= 5));
      assert.equal(months.flatMap(m => m.days).length, loan.instalments);
      assert.equal(months.reduce((sum,m) => sum + m.cost, 0), loan.instalments * loan.instalment);
    }
  }
});
