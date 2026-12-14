"""Copied extraction core from reference/chemtables_original.py; unused benchmark evaluation/imports removed."""
import os, json, re, time

def num_tokens_from_string(string, encoding, open_source=False):
    return len(encoding.encode(string))

class CellItem:
    def __init__(self, item: dict):
        self.cell_value = item['cell_value_processed']
        self.cell_raw = item['cell_value_raw']
        self.cell_index = item['cell_index']
        self.cell_index_num = item['cell_index_num']


class ChemTablesItem:
    def __init__(self, paper_table_id: str, table_item: dict, output_dir: str):
        self.paper_id = paper_table_id.split('::')[0]
        self.table_id = paper_table_id
        self.table_code = table_item['table_processed']
        self.table_code_full = table_item['table_raw']
        self.table_text = None
        self.cells_extracted = [CellItem(cell_item) for cell_item in table_item['numeric_cells']]
        self.cell_list_gold = table_item['cell_list_gold']

        self.output_dir = os.path.join(output_dir, self.table_id)
        
        self.cell_list_pred, self.last_pass_idx = self.load_predictions()
        self.current_pass_idx = self.last_pass_idx + 1
        self.fail_count = 0
        self.prompt = None
        self.prompt_response = None

    def load_predictions(self):
        if not os.path.exists(f'{self.output_dir}/pass_0_processed.jsonl'):
            return [], -1
        else:
            # Get the last pass
            last_pass_idx = max([int(file_name.split('_')[-2]) for file_name in os.listdir(self.output_dir) if file_name.startswith('pass') and file_name.endswith('processed.jsonl')])

            with open(f'{self.output_dir}/pass_{last_pass_idx}_processed.jsonl') as f:
                cell_list_pred = [json.loads(line) for line in [str(line) for line in f]]
                
            return cell_list_pred, last_pass_idx
        
    def get_next_prompt_cell(self) -> CellItem:
        if len(self.cell_list_pred) == 0:
            return self.cells_extracted[0]
        else:
            assert len(self.cell_list_pred) < len(self.cells_extracted)
            return self.cells_extracted[len(self.cell_list_pred)]
        
    def prompt_wrap(self, template: str, encoding, max_output_tokens, max_length, open_source=False) -> str:
        
        # Control the length of the table code and table text
        table_text = self.table_text
        if table_text is not None:
            table_code_text = f"{table_text}\n\n{self.table_code}"
        else:
            table_code_text = self.table_code

        if table_text is not None:
            while num_tokens_from_string(table_code_text, encoding, open_source) > (max_length/2) and table_text.strip() != '':
                print(f"Table code length: {num_tokens_from_string(table_code_text, encoding, open_source)}")
                table_text = '\n\n'.join(table_text.split('\n\n')[1:])
                table_code_text = f"{table_text}\n\n{self.table_code}"

        # Control the length of the predicted cell description
        next_prompt_cell = self.get_next_prompt_cell()
        prompt_cell_prefix = '{"value": ' + f'"{next_prompt_cell.cell_value}", "type":'

        cell_describe_idx = 0
        prompt_prefix = '\n'.join([json.dumps(cell_describe) for cell_describe in self.cell_list_pred[cell_describe_idx:]] + [prompt_cell_prefix])

        while num_tokens_from_string(prompt_prefix, encoding, open_source) + max_output_tokens + num_tokens_from_string(template, encoding, open_source) > (max_length-num_tokens_from_string(table_code_text, encoding, open_source)) and cell_describe_idx < len(self.cell_list_pred):
            print(f"prompt_prefix length: {num_tokens_from_string(prompt_prefix, encoding, open_source)}")
            # Remove the first cell description in the prompt prefix
            cell_describe_idx += 1
            prompt_prefix = '\n'.join([json.dumps(cell_describe) for cell_describe in self.cell_list_pred[cell_describe_idx:]] + [prompt_cell_prefix])

        if len(self.cell_list_pred) > 0:
            assert cell_describe_idx < len(self.cell_list_pred)
                                       
        assert "{{table_code_text}}" in template
        prompt = template.replace("{{table_code_text}}", table_code_text)

        assert "{{prompt_prefix}}" in prompt
        prompt = prompt.replace("{{prompt_prefix}}", prompt_prefix)

        num_prompt_tokens = num_tokens_from_string(prompt, encoding, open_source)
        assert num_prompt_tokens + max_output_tokens <= max_length
        print(f"Number of prompt tokens: {num_prompt_tokens}")

        self.prompt = prompt

        return prompt
    
    def update_pass_idx(self) -> None:
        self.last_pass_idx = self.current_pass_idx
        self.current_pass_idx = self.current_pass_idx + 1

    def increment_fail_count(self) -> None:
        self.fail_count = self.fail_count + 1

    def reset_fail_count(self) -> None:
        self.fail_count = 0

    def process_output(self, response: str) -> None:

        if response.startswith('{"value":'):
            if '"type":' not in response:
                response = response.lstrip().lstrip('{"value":')
            else:
                response = response[response.index('"type":')+len('"type":'):].lstrip()
        elif response.startswith('{'):
            response = response.lstrip('{')
        elif not response.lstrip().startswith('"'):
            response = '"' + response.lstrip()

        next_prompt_cell = self.get_next_prompt_cell()
        prompt_cell_prefix = '{"value": ' + f'"{next_prompt_cell.cell_value}", "type":'

        output_raw = prompt_cell_prefix + response

        # Parse the output to a list of JSON objects
        output_list = output_raw.split('\n')
        output_processed = []
        for output in output_list:

            # Handle potential escape characters for parsing
            if output.count('\\') > output.count('\\\\')*2:
                output = re.sub(r'\\{1}', r'\\\\', output)
                output = re.sub(r'\\{2,}', r'\\\\', output)

            # replace '\\\\"' in output with "'" (e.g., "the \\\\" is" -> "the ' is")
            if '\\\\"' in output:
                output = output.replace('\\\\"', "'")

            try:
                output = json.loads(output)
            except:
                if 'Other' in output and '"type":' in output:
                    output = output[:output.index('"type":')] + '"type": "Other"}'
                    output = json.loads(output)
                elif len(output_list) > 1:
                    continue
                else:
                    assert '"type":' in output
                    output = output[:output.index('"type":')] + '"type": "Other"}'
                    output = json.loads(output)

            if 'value' not in output or output['value'] in ['xx', '']:
                continue

            output_processed.append(output)
        return output_processed

    def update_output(self, response):

        self.prompt_response = response

        # Process the raw response
        output_processed = self.process_output(response)

        # Check if the output align with the extracted cells. If not, skip the output
        cell_idx, output_idx = 0, 0
        cell_list_expected = self.cells_extracted[len(self.cell_list_pred):]
        cell_values_expected = [cell.cell_value for cell in cell_list_expected]

        output_cleaned = []
        while cell_idx < len(cell_list_expected) and output_idx < len(output_processed):
            
            output = output_processed[output_idx]
            cell_exp_value = cell_list_expected[cell_idx].cell_value

            # Check the predicted cell value is the same as the desired cell value
            if output['value'] == cell_exp_value:
                output_cleaned.append(output)
                cell_idx += 1
                output_idx += 1
            else:
                assert cell_idx > 0 # The first cell should always be correct
                print(f"Cell {output['value']} not follow the desired order")
                print(f"Desired cells: {cell_values_expected}")
                break

        # Update the cell_list_pred
        self.cell_list_pred.extend(output_cleaned)

    def save_output(self, args):
                
        # Create the directory to store the output
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        # Dump the processed output to a jsonl file, where each line is a JSON object
        output_processed_path = os.path.join(self.output_dir, f"pass_{self.current_pass_idx}_processed.jsonl")
        with open(output_processed_path, 'w') as f:
            for output in self.cell_list_pred:
                json.dump(output, f)
                f.write('\n')

        # Dump the raw output to a txt file
        output_raw_path = os.path.join(self.output_dir, f"pass_{self.current_pass_idx}_output.txt")
        with open(output_raw_path, 'w') as f:
            f.write(self.prompt.strip() + self.prompt_response)

        # Dump the prompt input to a txt file
        prompt_input_path = os.path.join(self.output_dir, f"pass_{self.current_pass_idx}_prompt.txt")
        with open(prompt_input_path, 'w') as f:
            f.write(self.prompt)

        # Dump the prompting setting to a json file
        prompt_setting_path = os.path.join(self.output_dir, f"pass_{self.current_pass_idx}_setting.json")
        with open(prompt_setting_path, 'w') as f:
            json.dump(vars(args), f, indent=4)

    def save_error_message(self, prompt_list: list, response_list: list) -> None:

        # Create the directory to store the output
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        error_path = os.path.join(self.output_dir, '..', f"error.txt")
        
        for prompt, response in zip(prompt_list, response_list):

            if response[0] == False:
                error_message = response[1]
                with open(error_path, 'a') as f:
                    f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} {self.table_id} error message: {error_message}\n\n")
                    f.write(f"Prompt: {prompt}\n\n")

    def generate_cell_index(self):

        # Generate the cell index for the predicted cells based on the extracted cells
        cell_extract_idx, pred_idx = 0, 0
        cell_list_pred_indexed = []

        while cell_extract_idx < len(self.cells_extracted) and pred_idx < len(self.cell_list_pred):

            cell_extract = self.cells_extracted[cell_extract_idx]
            cell_pred = self.cell_list_pred[pred_idx]

            if cell_extract.cell_value == cell_pred['value']:
                cell_pred['cell_index'] = cell_extract.cell_index
                cell_list_pred_indexed.append(cell_pred)
                cell_extract_idx += 1
                pred_idx += 1
            else:
                assert cell_extract_idx > 0
                raise ValueError(f"Cell {cell_pred['value']} not follow the desired order")
            
        return cell_list_pred_indexed
    
