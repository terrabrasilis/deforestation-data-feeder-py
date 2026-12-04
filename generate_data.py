from collections import defaultdict
from datetime import date

from db_connect import execute_query
from utils import generate_json_file


# The first two digits of an IBGE municipality code identify its state.
# Names follow DASHBOARD_UF_CODES in deforestation_dashboard/src/app/util/constants.ts.
IBGE_STATES = {
    "11": "Rondônia", "12": "Acre", "13": "Amazonas", "14": "Roraima",
    "15": "Pará", "16": "Amapá", "17": "Tocantins", "21": "Maranhão",
    "22": "Piauí", "23": "Ceará", "24": "Rio Grande do Norte", "25": "Paraíba",
    "26": "Pernambuco", "27": "Alagoas", "28": "Sergipe", "29": "Bahia",
    "31": "Minas Gerais", "32": "Espírito Santo", "33": "Rio de Janeiro",
    "35": "São Paulo", "41": "Paraná", "42": "Santa Catarina",
    "43": "Rio Grande do Sul", "50": "Mato Grosso do Sul", "51": "Mato Grosso",
    "52": "Goiás", "53": "Distrito Federal",
}
STATE_SUFFIXES = {state.upper() for state in IBGE_STATES.values()}
STATE_ABBREVIATIONS = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())


def _metadata(record_id, name, description):
    record = {"id": record_id, "name": name}
    if description is not None:
        record["description"] = description
    return record


def _datasets():
    rows = execute_query('SELECT id, name, description FROM data ORDER BY id')
    return [_metadata(*row) for row in rows]


def _write_config(directory, dataset, **fields):
    document = {"data": dataset, **fields} if fields else dataset
    filename = dataset["name"].lower().replace(" ", "_") + ".json"
    generate_json_file(document, f"./output/config/{directory}", filename)


def generate_classes_json_files():
    rows = execute_query("""
        SELECT DISTINCT dc.id_data, c.id, c.name, c.description
        FROM data_class dc
        JOIN class c ON c.id = dc.id_class
        ORDER BY dc.id_data, c.id
    """)
    classes = defaultdict(list)
    for dataset_id, class_id, name, description in rows:
        classes[dataset_id].append(_metadata(class_id, name, description))

    for dataset in _datasets():
        _write_config("classes", dataset, classes=classes[dataset["id"]])


def generate_filter_json_files():
    for dataset in _datasets():
        _write_config("filters", dataset)


def generate_lois_json_files():
    rows = execute_query("""
        SELECT DISTINCT dl.id_data, l.id, l.name
        FROM data_loi_loinames dl
        JOIN loi_loinames ll ON ll.id = dl.id_loi_loinames
        JOIN loi l ON l.id = ll.id_loi
        ORDER BY dl.id_data, l.id
    """)
    lois = defaultdict(list)
    for dataset_id, loi_id, name in rows:
        lois[dataset_id].append({"gid": loi_id, "name": name, "loinames": []})

    for dataset in _datasets():
        _write_config("lois", dataset, lois=lois[dataset["id"]])


def _date_parts(value):
    return {"year": value.year, "month": value.month, "day": value.day}


def generate_periods_json_files():
    rows = execute_query("""
        SELECT id_data, start_date, end_date
        FROM period
        ORDER BY id_data, end_date, start_date
    """)
    periods = defaultdict(dict)
    for dataset_id, start, end in rows:
        # Match the published mask start date in config/periods.
        if start == date(1500, 8, 1):
            start = date(1500, 8, 10)
        periods[dataset_id][(start, end)] = {
            "startDate": _date_parts(start),
            "endDate": _date_parts(end),
            "features": [],
        }

    for dataset in _datasets():
        _write_config("periods", dataset, periods=list(periods[dataset["id"]].values()))


def _municipality_name(name, codibge):
    name_parts = name.rsplit("_", 1)
    code = str(codibge)
    state = IBGE_STATES.get(code[:2]) if len(code) == 7 else None
    suffix = name_parts[1].upper() if len(name_parts) == 2 else None
    if suffix in STATE_SUFFIXES or suffix in STATE_ABBREVIATIONS:
        municipality = name_parts[0].replace("_", " ")
        if suffix in STATE_SUFFIXES and (state is None or suffix == state.upper()):
            return f"{municipality}_{name_parts[1]}"
    else:
        municipality = name.replace("_", " ")
    if len(code) != 7 or state is None:
        raise ValueError(f"Cannot determine the state of {name!r} from codibge {codibge!r}")
    return f"{municipality}_{state}"


def generate_loinames_json_files():
    rows = execute_query("""
        SELECT DISTINCT dl.id_data, l.id, l.name, n.gid, n.name, n.codibge
        FROM data_loi_loinames dl
        JOIN loi_loinames ll ON ll.id = dl.id_loi_loinames
        JOIN loi l ON l.id = ll.id_loi
        LEFT JOIN loinames n ON n.gid = ll.gid_loinames
        ORDER BY dl.id_data, l.id, n.gid
    """)
    lois = defaultdict(dict)
    for dataset_id, loi_id, loi_name, gid, name, codibge in rows:
        groups = lois[dataset_id]
        if loi_id not in groups:
            groups[loi_id] = {"gid": loi_id, "name": loi_name, "loinames": []}
        if gid is not None:
            if loi_name == "mun":
                if codibge is None:
                    raise ValueError(f"Municipality {name!r} (gid {gid}) has no codibge")
                name = _municipality_name(name, codibge)
            if loi_name == "uf" and codibge is not None and str(codibge) not in IBGE_STATES:
                raise ValueError(f"Invalid codibge for state {name!r} (gid {gid}): {codibge!r}")
            entry = {"gid": gid, "loiname": name}
            if loi_name in ("mun", "uf") and codibge is not None:
                entry["codibge"] = codibge
            groups[loi_id]["loinames"].append(entry)

    for dataset in _datasets():
        _write_config("loinames", dataset, lois=list(lois[dataset["id"]].values()))


def generate_data_json_files():

    print("\n" + "-" * 70)
    print("Starting the generation of JSON files from the data folder...")
    print("-" * 70)

    output_dir = './output/data'

    get_periods_and_dates_query = 'select id as period_id, id_data from "period" p'
    periods_and_dates = execute_query(get_periods_and_dates_query)

    save_results = {}
    
    for period, data_class in periods_and_dates:
        query = f'''
            SELECT f.id_data_class, d."name", c."name", dc.id_class, ll.id_loi, f.id_period, p.start_date, p.end_date, 
                f.id_data_loi_loinames, SUM(f.area_km2) AS total_area_km2
            FROM features f
            JOIN period p ON p.id = f.id_period
            JOIN data_class dc ON f.id_data_class = dc.id
            JOIN data d ON d.id = dc.id_data
            JOIN class c ON c.id = dc.id_class
            JOIN loi_loinames ll on ll.id = f.id_data_loi_loinames
            WHERE f.id_period = {int(period)} AND f.id_data_class = {int(data_class)}
            GROUP BY f.id_data_class, d."name", c."name", dc.id_class, ll.id_loi, f.id_period, p.start_date, p.end_date, f.id_data_loi_loinames
        '''
               
        data_result = execute_query(query)
        
        if data_result:
            if data_class not in save_results:
                save_results[data_class] = []
            save_results[data_class].extend(data_result)
    
    for data_id, data_info in save_results.items():
        periods_dict = defaultdict(lambda: {"startDate": {}, "endDate": {}, "features": []})
        output = {}
        
        for item in data_info:
            (data_class, name, clazz, class_id,  id_loi, period, start_date, end_date, loi, area) = item
            
            output["name"] = name
            output["clazz"] = clazz
            
            period_key = (start_date, end_date)
            if not periods_dict[period_key]["startDate"]:
                periods_dict[period_key]["startDate"] = {
                    "year": start_date.year,
                    "month": start_date.month,
                    "day": start_date.day
                }
                periods_dict[period_key]["endDate"] = {
                    "year": end_date.year,
                    "month": end_date.month,
                    "day": end_date.day
                }
            
            feature = {
                "loi": id_loi,
                "loiname": loi,
                "areas": [{"type": class_id, "area": area}]
            }
            
            periods_dict[period_key]["features"].append(feature)
        
        output["periods"] = [
            period for _, period in sorted(
                periods_dict.items(),
                key=lambda item: (item[0][0], item[0][1])
            )
        ]
        
        json_filename = f"{name.lower().replace(' ', '_')}.json"
        generate_json_file(output, output_dir, json_filename)


if __name__ == "__main__":
    generate_classes_json_files()
    generate_filter_json_files()
    generate_lois_json_files()
    generate_periods_json_files()
    generate_loinames_json_files()
    generate_data_json_files()
