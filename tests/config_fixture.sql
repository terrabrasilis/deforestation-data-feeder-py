CREATE TABLE data (id INTEGER PRIMARY KEY, name TEXT, description TEXT);
CREATE TABLE class (id INTEGER PRIMARY KEY, name TEXT, description TEXT);
CREATE TABLE data_class (id INTEGER PRIMARY KEY, id_data INTEGER, id_class INTEGER);
CREATE TABLE period (id INTEGER PRIMARY KEY, id_data INTEGER, start_date DATE, end_date DATE);
CREATE TABLE loi (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE loinames (gid INTEGER PRIMARY KEY, name TEXT, codibge INTEGER);
CREATE TABLE loi_loinames (id INTEGER PRIMARY KEY, id_loi INTEGER, gid_loinames INTEGER);
CREATE TABLE data_loi_loinames (id INTEGER PRIMARY KEY, id_data INTEGER, id_loi_loinames INTEGER);

INSERT INTO data VALUES (1, 'TEST NORTH', 'series A'), (2, 'TEST SOUTH', 'series B'), (3, 'TEST EMPTY', NULL);
INSERT INTO class VALUES (10, 'forest', 'native'), (20, 'water', NULL), (30, 'field', 'open');
INSERT INTO data_class VALUES (1, 1, 20), (2, 1, 10), (3, 2, 30), (4, 1, 10);
INSERT INTO period VALUES
    (1, 1, '2023-08-01', '2024-07-31'), (2, 1, '1500-08-01', '2000-07-31'),
    (3, 2, '2024-02-29', '2025-01-15'), (4, 1, '2023-08-01', '2024-07-31'),
    (5, 2, '1499-07-31', '1500-08-01'), (6, 1, '1500-08-10', '2000-07-31'),
    (7, 2, '1500-08-01', '2007-07-31');

INSERT INTO loi VALUES (1, 'uf'), (2, 'mun'), (3, 'consunit'), (4, 'indi'), (5, 'other');
INSERT INTO loinames VALUES
    (101, 'Mato Grosso', NULL), (102, 'Vila Nova', 5100001),
    (103, 'Vila Nova', 5200001), (104, 'Lago_Azul_mAtO gRoSsO', 5100002),
    (105, 'Reserva Azul', 71), (106, 'Área Sul', NULL),
    (107, 'Serra Azul_MT', 5100003), (108, 'Porto_do Vale_inválido', 5200002),
    (109, 'Porto_do_Vale', 5200003), (110, 'Vila_Goiás', 5100004),
    (111, 'Serra_de Dentro_go', 5100005),
    (112, 'Goiás', 52), (113, 'Aldeia Norte', 72),
    (114, 'Outra área', 73), (115, 'Rio Azul_Goiás', 5200004);
INSERT INTO loi_loinames VALUES
    (301, 1, 101), (302, 2, 102), (303, 2, 103), (304, 2, 104),
    (305, 3, 105), (306, 4, 106), (307, 2, 102), (308, 3, NULL),
    (309, 2, 107), (310, 2, 108), (311, 2, 109), (312, 2, 110), (313, 2, 111),
    (314, 1, 112), (315, 4, 113), (316, 5, 114), (317, 2, 115);
INSERT INTO data_loi_loinames VALUES
    (801, 1, 301), (802, 1, 302), (803, 1, 303), (804, 1, 304),
    (805, 1, 305), (806, 2, 306), (807, 1, 307), (808, 1, 302),
    (809, 2, 308), (810, 1, 309), (811, 1, 310),
    (812, 1, 311), (813, 1, 312), (814, 1, 313),
    (815, 1, 314), (816, 2, 315), (817, 2, 316), (818, 1, 317);
