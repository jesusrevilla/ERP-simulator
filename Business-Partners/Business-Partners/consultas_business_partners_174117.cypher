CREATE (s:Supplier {
    name:'Proveedor A',
    leadTimeDays:10,
    moq:100,
    preferredVendor:false,
    active:true
});

CREATE (s:Supplier {
    name:'Proveedor B',
    leadTimeDays:5,
    moq:50,
    preferredVendor:true,
    active:true
});

CREATE (s:Supplier {
    name:'Proveedor C',
    leadTimeDays:3,
    moq:20,
    preferredVendor:false,
    active:false
});

MATCH (s:Supplier)
RETURN s;

MATCH (s:Supplier)
WHERE s.preferredVendor = true
RETURN s;

MATCH (s:Supplier)
WHERE s.active = true
RETURN s.name, s.leadTimeDays, s.moq
ORDER BY s.leadTimeDays ASC;
