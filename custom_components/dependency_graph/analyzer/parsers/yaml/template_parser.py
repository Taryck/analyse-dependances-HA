from ...parsers.base_parser import BaseParser
from ...readers.include_resolver import ORIGIN, unwrap

DOMAINS = ('sensor','binary_sensor','switch','number','select','button','text',
           'cover','light','fan','lock','weather','alarm_control_panel','vacuum')


class TemplateParser(BaseParser):
    def parse(self, blocks, source_file="configuration.yaml"):
        if not isinstance(blocks, list):
            return
        for i, block in enumerate(blocks):
            block, filename = unwrap(block, source_file)
            if not isinstance(block, dict):
                continue
            shared = {k: v for k, v in block.items() if k not in (*DOMAINS, ORIGIN)}
            for domain in DOMAINS:
                entries, domain_file = unwrap(block.get(domain, []), filename)
                if isinstance(entries, dict):
                    entries = [entries]
                if not isinstance(entries, list):
                    continue
                for j, item in enumerate(entries):
                    item, item_file = unwrap(item, domain_file)
                    if not isinstance(item, dict):
                        continue
                    uid = item.get('unique_id')
                    if not uid:
                        # Pas de rapprochement par nom : identité technique uniquement.
                        self.db.error(item_file, f'Template {domain} sans unique_id : {item.get("name", "?")}')
                    oid = f'template_{domain}.{uid}' if uid else f'template_{domain}_config.anonymous-{i}-{j}'
                    self.add(oid, domain, f'template_{domain}', 'yaml',
                             item_file, item.get('name'), unique_id=uid,
                             attributes={**item, 'yaml_shared_configuration': shared})
