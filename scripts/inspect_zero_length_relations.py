import osmium

class RelationInspector(osmium.SimpleHandler):

    def __init__(self):
        super().__init__()
        self.relation_count = 0

    def relation(self, relation):
        self.relation_count += 1

        if self.relation_count <= 10:
            print(
                f"Relation ID: {relation.id}, "
                f"Tags: {dict(relation.tags)}"
            )


if __name__ == "__main__":
    handler = RelationInspector()

    print("Starting PBF inspection...")

    handler.apply_file(
        "data/raw/osm/bulgaria-250101.osm.pbf"
    )

    print("Inspection completed.")
    print("Total relations processed:", handler.relation_count)