db.suppliers.find(
    { active: true }
).sort(
    { leadTime: 1 }
)
