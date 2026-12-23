from ...parsers.base_parser import BaseParser
from ...readers.include_resolver import unwrap

class AutomationParser(BaseParser):
    def parse(self, entries, source_file="configuration.yaml"):
        if entries is None or entries == {} or entries == []:
            return
        if not isinstance(entries, list):
            self.db.error('configuration.yaml', 'automation doit être une liste')
            return
        for i, item in enumerate(entries):
            item, filename = unwrap(item, source_file)
            if not isinstance(item, dict):
                continue
            config_id = item.get('id')
            if config_id is None:
                self.db.error(filename, f"Automatisation sans id : {item.get('alias','?')}")
                # Un objet technique permet de retrouver son code sans inventer d’entity_id.
                self.add(f'automation_config.anonymous-{i}', 'automation', 'automation',
                         'yaml', filename, item.get('alias'), attributes=item)
                continue
            self.add(f'automation_config.{config_id}', 'automation', 'automation',
                     'yaml', filename, item.get('alias'),
                     config_id=config_id, attributes=item)
