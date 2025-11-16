"""Adapter for converting function definitions between OpenAI and Gemini formats.

This module provides robust conversion between different LLM function formats:

OpenAI Format:
{
    "type": "function",
    "function": {
        "name": "func_name",
        "description": "description",
        "parameters": {
            "type": "object",
            "properties": {
                "param1": {"type": "string", "description": "desc"}
            },
            "required": ["param1"]
        }
    }
}

Gemini Format:
{
    "name": "func_name",
    "description": "description",
    "parameters": [
        {
            "type": "string",
            "description": "desc",
            "required": true
        }
    ]
}
"""

from typing import Dict, List, Union, Any, Tuple, Optional
from enum import Enum
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OpenAIType(str, Enum):
    """OpenAI parameter types."""
    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    OBJECT = "object"
    ARRAY = "array"
    NULL = "null"

class GeminiType(str, Enum):
    """Gemini parameter types."""
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"

class FunctionFormatConverter:
    """Utility for converting between OpenAI and Gemini function formats."""

    @staticmethod
    def openai_type_to_gemini(openai_type: str) -> str:
        """Convert OpenAI type to Gemini type."""
        type_mapping = {
            OpenAIType.STRING: GeminiType.STRING,
            OpenAIType.NUMBER: GeminiType.NUMBER,
            OpenAIType.INTEGER: GeminiType.NUMBER,  # Gemini doesn't distinguish between number types
            OpenAIType.BOOLEAN: GeminiType.BOOLEAN,
            OpenAIType.ARRAY: GeminiType.ARRAY,
            OpenAIType.OBJECT: GeminiType.OBJECT,  # Complex objects are passed as JSON strings
            OpenAIType.NULL: GeminiType.STRING,    # Null becomes optional string
        }
        return type_mapping.get(openai_type, GeminiType.STRING)

    @staticmethod
    def gemini_type_to_openai(gemini_type: str) -> str:
        """Convert Gemini type to OpenAI type."""
        type_mapping = {
            GeminiType.STRING: OpenAIType.STRING,
            GeminiType.NUMBER: OpenAIType.NUMBER,
            GeminiType.BOOLEAN: OpenAIType.BOOLEAN,
            GeminiType.ARRAY: OpenAIType.ARRAY,
            GeminiType.OBJECT: OpenAIType.OBJECT,
        }
        return type_mapping.get(gemini_type, OpenAIType.STRING)

    @classmethod
    def process_schema(cls, schema: Dict) -> Dict:
        """Process OpenAI schema to ensure all required fields for Gemini at all levels."""
        if not isinstance(schema, dict):
            return schema

        # Create a new dict to avoid modifying the input
        processed = schema.copy()

        # Ensure type field exists at current level
        if "type" not in processed:
            processed["type"] = "object"  # Default to object type
            
        # Process nested properties
        if "properties" in processed:
            processed_props = {}
            for prop_name, prop_schema in processed["properties"].items():
                if isinstance(prop_schema, dict):
                    # Ensure each property has a type
                    if "type" not in prop_schema:
                        prop_schema = prop_schema.copy()
                        prop_schema["type"] = "string"  # Default to string type for properties
                    processed_props[prop_name] = cls.process_schema(prop_schema)
                else:
                    # If property is not a dict, wrap it with type information
                    processed_props[prop_name] = {"type": "string", "value": prop_schema}
            processed["properties"] = processed_props
                    
        # Handle array items
        if processed.get("type") == "array" and "items" in processed:
            if isinstance(processed["items"], dict):
                if "type" not in processed["items"]:
                    processed["items"] = processed["items"].copy()
                    processed["items"]["type"] = "object"  # Default array items to object
                if processed["items"].get("type") == "object" and not processed["items"].get("properties"):
                    # Add default properties for empty object items
                    processed["items"]["properties"] = {"value": {"type": "string"}}
                processed["items"] = cls.process_schema(processed["items"])
            else:
                # If items is not a dict, wrap it with type information
                processed["items"] = {"type": "string", "value": processed["items"]}
                
        # Handle additionalProperties
        if "additionalProperties" in processed and isinstance(processed["additionalProperties"], dict):
            processed["additionalProperties"] = cls.process_schema(processed["additionalProperties"])
            
        # Handle patternProperties
        if "patternProperties" in processed:
            processed_patterns = {}
            for pattern, pattern_schema in processed["patternProperties"].items():
                processed_patterns[pattern] = cls.process_schema(pattern_schema)
            processed["patternProperties"] = processed_patterns

        # Ensure required fields are properly formatted
        if "required" in processed and isinstance(processed["required"], list):
            # Keep required fields that exist in properties
            if "properties" in processed:
                processed["required"] = [field for field in processed["required"] if field in processed["properties"]]
                    
        return processed

    @classmethod
    def handle_union_types(cls, function_definition: Dict) -> Dict:
        """Handle union types by selecting the most appropriate non-null type."""
        if not isinstance(function_definition, dict):
            return {
                "type": "OBJECT",
                "properties": {"value": {"type": "STRING"}}
            }
    
        result = function_definition.copy()
        
        # Ensure type field exists
        if "type" not in result:
            result["type"] = "OBJECT"
        else:
            result["type"] = str(result["type"]).upper()
        
        # Handle anyOf at current level
        if "anyOf" in result:
            types = [t for t in result['anyOf'] if t.get('type') != 'null']
            if types:
                # Choose the most specific type available
                type_priority = ['STRING', 'NUMBER', 'INTEGER', 'BOOLEAN', 'ARRAY', 'OBJECT']
                chosen_type = None
                
                # First try to find a simple type
                for priority_type in type_priority:
                    for t in types:
                        if t.get('type', '').upper() == priority_type:
                            chosen_type = t
                            break
                    if chosen_type:
                        break
                
                # If no simple type found, use the first object type
                if not chosen_type:
                    chosen_type = types[0]
                    if "type" not in chosen_type:
                        chosen_type["type"] = "OBJECT"
                
                # Merge chosen type properties into result
                result.update(chosen_type)
                result["type"] = str(result["type"]).upper()
            
            del result['anyOf']
        
        # Handle nested properties
        if 'properties' in result:
            result['properties'] = {
                k: cls.handle_union_types(v) 
                for k, v in result['properties'].items()
            }
        
        # Handle array items
        if 'items' in result:
            result['items'] = cls.handle_union_types(result['items'])
        
        # Ensure OBJECT types have properties
        if result["type"] == "OBJECT" and "properties" not in result:
            result["properties"] = {"value": {"type": "STRING"}}
        
        # Ensure ARRAY types have items with properties
        if result["type"] == "ARRAY" and "items" not in result:
            result["items"] = {
                "type": "OBJECT",
                "properties": {"value": {"type": "STRING"}}
            }
        
        return result

    @classmethod
    def clean_schema(cls, schema: Any) -> Any:
        """
        Recursively clean schema by removing additionalProperties and ensuring valid structure.
        Handles nested objects, arrays, and various schema properties.
        
        Args:
            schema: The schema to clean (can be dict, list, or primitive)
            
        Returns:
            Cleaned schema with additionalProperties removed and valid structure
        """
        if not isinstance(schema, (dict, list)):
            return schema
            
        # Handle lists (arrays in schema)
        if isinstance(schema, list):
            return [cls.clean_schema(item) for item in schema]
            
        # Create a new dict to avoid modifying during iteration
        cleaned = {}
        
        for key, value in schema.items():
            # Skip additionalProperties at any level
            if key == "additionalProperties":
                continue
                
            # Clean nested objects and arrays
            if isinstance(value, (dict, list)):
                cleaned_value = cls.clean_schema(value)
            else:
                cleaned_value = value
                
            cleaned[key] = cleaned_value
            
        # Ensure required fields are valid
        if "required" in cleaned and isinstance(cleaned["required"], list):
            if "properties" in cleaned:
                # Only keep required fields that exist in properties
                cleaned["required"] = [
                    field for field in cleaned["required"]
                    if isinstance(field, str) and field in cleaned["properties"]
                ]
                if not cleaned["required"]:
                    del cleaned["required"]
        
        # Handle object type schemas
        if cleaned.get("type") == "object":
            # Ensure properties exists for objects
            if "properties" not in cleaned:
                cleaned["properties"] = {}
            
            # Clean all properties
            if isinstance(cleaned["properties"], dict):
                cleaned_props = {}
                for prop_name, prop_schema in cleaned["properties"].items():
                    if isinstance(prop_schema, dict):
                        cleaned_prop = cls.clean_schema(prop_schema)
                        # Skip empty properties
                        if cleaned_prop:
                            cleaned_props[prop_name] = cleaned_prop
                cleaned["properties"] = cleaned_props
                
        # Handle array type schemas
        elif cleaned.get("type") == "array" and "items" in cleaned:
            if isinstance(cleaned["items"], dict):
                cleaned["items"] = cls.clean_schema(cleaned["items"])
                
        # Special handling for parameters schema
        if "parameters" in cleaned and isinstance(cleaned["parameters"], dict):
            params = cleaned["parameters"]
            
            # Ensure type is set for parameters
            if "type" not in params:
                params["type"] = "object"
                
            # Clean parameters using the same logic
            cleaned["parameters"] = cls.clean_schema(params)
            
        return cleaned

    @classmethod
    def openai_to_gemini(cls, openai_function: Dict) -> Dict:
        """Convert OpenAI function format to Gemini format."""
        try:
            if not isinstance(openai_function, dict):
                return openai_function
            
            # Create a deep copy to avoid modifying the original
            function_copy = openai_function.copy()
            
            # Handle both wrapped and unwrapped functions
            function = function_copy.get("function", function_copy)
            
            # Handle parameters recursively
            if "parameters" in function:
                try:
                    function["parameters"] = cls.handle_union_types(function["parameters"])
                    
                    # Handle nested properties
                    if "properties" in function["parameters"]:
                        for key, value in function["parameters"]["properties"].items():
                            function["parameters"]["properties"][key] = cls.handle_union_types(value)
                except Exception as e:
                    logging.warning(f"Error handling parameters: {str(e)}. Using default object type.")
                    function["parameters"] = {"type": "OBJECT"}
            
            # Convert the function format
            gemini_function = {
                "name": function.get("name", ""),
                "description": function.get("description", ""),
                "parameters": function.get("parameters", {"type": "OBJECT"})
            }
            
            # Process parameters recursively to handle nested objects and arrays
            def process_schema(schema: Dict) -> Dict:
                if not isinstance(schema, dict):
                    return schema
                
                # Ensure type field exists and keep as type (not type_)
                result = {}
                
                # Convert type_ to type and handle format
                if "type" in schema:
                    result["type"] = cls.openai_type_to_gemini(schema["type"])
                else:
                    result["type"] = "object"  # Default to object if no type specified

                # Copy description if present
                if "description" in schema:
                    result["description"] = schema["description"]

                # Handle properties for objects
                if schema.get("type") == "object":
                    logger.info(f"Processing properties for schema: {schema}")
                    result["properties"] = {}
                    if "properties" in schema and schema["properties"]:
                        # Process existing properties
                        for prop_name, prop_schema in schema["properties"].items():
                            if isinstance(prop_schema, dict):
                                result["properties"][prop_name] = process_schema(prop_schema)
                            else:
                                # Handle non-dict properties
                                result["properties"][prop_name] = {
                                    "type": "string",
                                    "value": prop_schema
                                }
                    else:
                        # Special handling for Gmail send email attachment
                        if "attachment" in str(schema):
                            logger.info(f"Found attachment in schema: {schema}")
                            result["properties"] = {
                                "filename": {
                                    "type": "string",
                                    "description": "Name of the attachment file"
                                },
                                "content": {
                                    "type": "string",
                                    "description": "Base64 encoded content of the attachment"
                                },
                                "mime_type": {
                                    "type": "string",
                                    "description": "MIME type of the attachment"
                                }
                            }
                        else:
                            # Add dummy property for empty objects to satisfy Gemini
                            result["properties"]["_dummy"] = {
                                "type": "string",
                                "description": "Placeholder parameter for empty object"
                            }
                    if "required" in schema:
                        result["required"] = schema["required"]

                # Handle array items
                elif schema.get("type") == "array" and "items" in schema:
                    if isinstance(schema["items"], dict):
                        result["items"] = process_schema(schema["items"])
                    else:
                        # Handle non-dict items
                        result["items"] = {
                            "type": "string",
                            "value": schema["items"]
                        }

                return result

            # Process the main function schema
            parameters = process_schema(cls.process_schema(function.get("parameters", {})))
            
            # Create the Gemini function format with function_declarations
            result_function = {
                "name": function.get("name", ""),
                "description": function.get("description", ""),
                "parameters": parameters,
                "function_declarations": [{
                    "name": function.get("name", ""),
                    "description": function.get("description", ""),
                    "parameters": parameters
                }]
            }
            
            # Clean the schema to remove any additionalProperties and fix structure
            # Clean at multiple levels to ensure thoroughness
            result_function = cls.clean_schema(result_function)
            result_function["parameters"] = cls.clean_schema(result_function.get("parameters", {}))
            if "function_declarations" in result_function and result_function["function_declarations"]:
                for i, decl in enumerate(result_function["function_declarations"]):
                    if isinstance(decl, dict):
                        result_function["function_declarations"][i] = cls.clean_schema(decl)
            
            # Clean the final result
            final_result = {
                "type": "function",
                "function": result_function
            }
            
            return cls.clean_schema(final_result)
        except Exception as e:
            logger.error(f"Error converting OpenAI to Gemini format: {e}")
            logger.error(f"Input function: {json.dumps(openai_function, indent=2)}")
            return openai_function

    @classmethod
    def gemini_to_openai(cls, gemini_function: Dict) -> Dict:
        """Convert Gemini function format to OpenAI format."""
        try:
            # Get function declarations
            function_decl = gemini_function.get("function_declarations", [{}])[0]
            base_function = gemini_function.get("function", {})

            # Process parameters recursively to handle nested objects and arrays
            def process_schema(schema: Dict) -> Dict:
                if not isinstance(schema, dict):
                    return schema

                result = {}
                
                # Convert type_ to type and handle format
                if "type_" in schema:
                    result["type"] = cls.gemini_type_to_openai(schema["type_"])
                elif "type" in schema:
                    result["type"] = cls.gemini_type_to_openai(schema["type"])
                else:
                    result["type"] = "object"  # Default to object if no type specified

                # Copy description if present
                if "description" in schema:
                    result["description"] = schema["description"]

                # Handle properties for objects
                if schema.get("type_", schema.get("type")) in ["object", GeminiType.OBJECT]:
                    if "properties" in schema:
                        # Filter out dummy properties we added for Gemini
                        props = {k: v for k, v in schema["properties"].items() 
                               if not (k == "_dummy" and v.get("description", "").startswith("Placeholder"))}
                        
                        # Only add properties if we have real ones
                        if props:
                            result["properties"] = {}
                            for prop_name, prop_schema in props.items():
                                result["properties"][prop_name] = process_schema(prop_schema)
                            # Ensure required field is present
                            if "required" in schema:
                                result["required"] = schema["required"]

                # Handle array items
                elif schema.get("type_", schema.get("type")) in ["array", GeminiType.ARRAY]:
                    if "items" in schema:
                        result["items"] = process_schema(schema["items"])

                return result

            # Process parameters from both function_decl and base_function
            parameters = process_schema(cls.process_schema(function_decl.get("parameters", base_function.get("parameters", {}))))

            # Create function with declarations
            result_function = {
                "description": function_decl.get("description", base_function.get("description", "")),
                "name": function_decl.get("name", base_function.get("name", "")),
                "parameters": parameters,
            }

            # Return in OpenAI format with type field
            return {
                "type": "function",
                "function": result_function
            }
        except Exception as e:
            logger.error(f"Error converting Gemini to OpenAI format: {e}")
            logger.error(f"Input function: {json.dumps(gemini_function, indent=2)}")
            return gemini_function

    def sanitize_tool_for_gemini(self, tool):
        """Convert union types to single types that Gemini can handle"""
        if isinstance(tool, dict) and "parameters" in tool:
            sanitized_params = {}
            for param_name, param_def in tool["parameters"].items():
                # If parameter has anyOf/oneOf, pick the first type
                if "anyOf" in param_def:
                    param_def = param_def["anyOf"][0]
                elif "oneOf" in param_def:
                    param_def = param_def["oneOf"][0]
                sanitized_params[param_name] = param_def
            tool["parameters"] = sanitized_params
        return tool

    @classmethod
    def smart_convert(cls, functions: List[Dict], target_format: Optional[str] = None, config_list: Optional[List[Dict]] = None) -> List[Dict]:
        """
        Automatically detect and convert between OpenAI and Gemini formats.
        
        Args:
            functions: List of function definitions in either OpenAI or Gemini format
            target_format: Optional target format ("openai" or "gemini")
            config_list: Optional config list to detect target format from
            
        If neither target_format nor config_list is provided:
            - Detects format from input based on type_ vs type in parameters
            - Converts to opposite format (OpenAI -> Gemini, Gemini -> OpenAI)
        """
        VALID_FORMATS = {"openai", "gemini"}

        def is_gemini_format(tool: Dict) -> bool:
            return (
                "type_" in tool.get("function", {}).get("parameters", {}) or 
                "function_declarations" in tool.get("function", {})
            )
            
        def is_openai_format(tool: Dict) -> bool:
            return (
                isinstance(tool, dict) and 
                "type" in tool and 
                tool["type"] == "function" and
                "type" in tool.get("function", {}).get("parameters", {})
            )

        def detect_target_format(config: Optional[Dict]) -> str:
            if isinstance(config, dict):
                if "model" in config:
                    model = str(config.get("model", "")).lower()
                    api_type = str(config.get("api_type", ""))
                    if "gemini" in model or api_type == "google":
                        return "gemini"
                    return "openai"
                elif "config_list" in config:
                    nested_config = config.get("config_list")
                    if isinstance(nested_config, list) and len(nested_config) > 0:
                        return detect_target_format(nested_config[0])
            elif isinstance(config, list) and len(config) > 0:
                return detect_target_format(config[0])
            return "openai"

        try:
            if not functions:
                return functions

            # Pre-process to ensure required fields
            processed_functions = []
            for func in functions:
                if "function" in func:
                    func_def = func["function"]
                    if "parameters" in func_def:
                        params = func_def["parameters"]
                        # Special handling for Gmail send email parameters
                        if "attachment" in str(params):
                            logger.info("Found attachment parameter, adding properties")
                            if isinstance(params, dict) and "properties" in params:
                                params["properties"]["attachment"] = {
                                    "type": "object",
                                    "properties": {
                                        "filename": {
                                            "type": "string",
                                            "description": "Name of the attachment file"
                                        },
                                        "content": {
                                            "type": "string",
                                            "description": "Base64 encoded content of the attachment"
                                        },
                                        "mime_type": {
                                            "type": "string",
                                            "description": "MIME type of the attachment"
                                        }
                                    }
                                }
                        func_def["parameters"] = cls.process_schema(params)
                processed_functions.append(func)

            # Determine target format
            if target_format:
                target = str(target_format).lower()
                if target not in VALID_FORMATS:
                    logger.error(f"Invalid target_format: {target_format}. Must be one of {VALID_FORMATS}")
                    return functions
            elif config_list:
                target = detect_target_format(config_list[0] if config_list else None)
            else:
                # Auto-detect from first function and convert to opposite
                first_func = functions[0]
                # Check if input is Gemini format (has type_)
                if "type_" in first_func.get("function", {}).get("parameters", {}):
                    target = "openai"  # Convert Gemini -> OpenAI
                # Check if input is OpenAI format (has type)
                elif "type" in first_func.get("function", {}).get("parameters", {}):
                    target = "gemini"  # Convert OpenAI -> Gemini
                else:
                    target = "openai"  # Default if format not detected
            
            result = []
            for func in processed_functions:
                if target == "gemini":
                    # Need Gemini format
                    if not is_gemini_format(func):
                        result.append(cls.openai_to_gemini(func))
                    else:
                        result.append(func)
                else:
                    # Need OpenAI format
                    if not is_openai_format(func):
                        result.append(cls.gemini_to_openai(func))
                    else:
                        result.append(func)
            return result
        except Exception as e:
            logger.error(f"Error in smart_convert: {e}")
            return functions

    @classmethod
    def smart_wrap(cls, tools: List[Dict], config_list: List[Dict] = None) -> List[Dict]:
        """
        DEPRECATED: Use smart_convert instead.
        Smart wrapper that auto-detects and converts between formats.
        """
        try:
            # If no tools, return as is
            if not tools:
                return tools
                
            # Detect format from input first
            first_tool = tools[0]
            input_format = None
            
            # Check if input is Gemini format (has type_)
            if "type_" in first_tool.get("function", {}).get("parameters", {}):
                input_format = "openai"  # Convert Gemini -> OpenAI
            # Check if input is OpenAI format (has type)
            elif "type" in first_tool.get("function", {}).get("parameters", {}):
                input_format = "gemini"  # Convert OpenAI -> Gemini
            
            # If config_list provided, it overrides input format
            if config_list and isinstance(config_list, list) and len(config_list) > 0:
                config = config_list[0]
                # Detect target format from config
                if "gemini" in str(config.get("model", "")).lower() or config.get("api_type") == "google":
                    target_format = "gemini"
                else:
                    target_format = "openai"
            else:
                # Use opposite of input format if detected, otherwise default to OpenAI
                target_format = input_format or "openai"
            
            return cls.smart_convert(tools, target_format=target_format)
        except Exception as e:
            logger.error(f"Error in smart_wrap: {e}")
            return tools

    @classmethod
    def adapt_llm_config(cls, config: Dict) -> Dict:
        """Adapt entire LLM config based on model type.
        
        Args:
            config: LLM configuration dictionary containing model and functions.
            
        Returns:
            Adapted configuration with properly formatted functions.
        """
        if not config:
            return config
            
        try:
            if "functions" not in config:
                return config
                
            # First wrap tools appropriately
            config["functions"] = cls.smart_convert(config["functions"])
            
            # Then convert to Gemini format if needed
            model = config.get("model", "").lower()
            if "gemini" in model:
                logger.info("Converting functions to Gemini format")
                config["functions"] = [
                    cls.openai_to_gemini(tool) 
                    for tool in config["functions"]
                ]
                
            return config
            
        except Exception as e:
            logger.error(f"Error adapting LLM config: {e}")
            return config  # Return original config on error

    @classmethod
    def wrap_tools(cls, tools: List[Dict]) -> List[Dict]:
        """Wrap raw tool definitions in OpenAI function format."""
        wrapped_tools = []
        for tool in tools:
            if "type" not in tool:  # Only wrap if not already wrapped
                wrapped_tools.append({
                    "type": "function",
                    "function": tool
                })
            else:
                wrapped_tools.append(tool)
        return wrapped_tools

    @classmethod
    def convert_tools(cls, tools: List[Dict], target: str = "gemini") -> List[Dict]:
        """Convert a list of tools/functions between formats.
        
        Args:
            tools: List of function definitions.
            target: Target format ("gemini" or "openai").
        
        Returns:
            List of converted function definitions.
        """
        # First ensure tools are wrapped in OpenAI format
        wrapped_tools = cls.wrap_tools(tools)
        
        if target.lower() == "gemini":
            return [
                cls.openai_to_gemini(tool)
                for tool in wrapped_tools
            ]
        elif target.lower() == "openai":
            return wrapped_tools
        else:
            raise ValueError("Target must be either 'gemini' or 'openai'")

    @classmethod
    def adapt_tools_for_model(cls, tools: List[Dict], model: str) -> List[Dict]:
        """Adapt tools for a specific model.
        
        Args:
            tools: List of function definitions.
            model: Model identifier (e.g., "gpt-4", "gemini-pro").
            
        Returns:
            Properly formatted tools for the specified model.
        """
        try:
            if "gemini" in model.lower():
                return cls.convert_tools(tools, target="gemini")
            else:
                return cls.wrap_tools(tools)
        except Exception as e:
            logger.error(f"Error adapting tools for model {model}: {e}")
            return tools  # Return original tools on error
            
    @classmethod
    def wrap_openai_tool(cls, tool: Dict) -> Dict:
        """Wrap an OpenAI tool definition for model compatibility.
        
        This method takes an OpenAI-formatted tool and ensures it's properly
        formatted for the target model while preserving the exact structure.
        
        Args:
            tool: A tool definition in OpenAI format
            
        Returns:
            The tool definition wrapped appropriately
        """
        # If already has type field, it's properly wrapped
        if "type" in tool and tool["type"] == "function":
            return tool
            
        # Wrap in OpenAI format while preserving structure
        return {
            "type": "function",
            "function": tool
        }

    @classmethod
    def wrap_openai_tools_in_config(cls, llm_config: Dict) -> Dict:
        """Wrap tools in an LLM config while preserving structure.
        
        Args:
            llm_config: The LLM configuration dictionary
            
        Returns:
            Config with properly wrapped tools
        """
        if not llm_config or "tools" not in llm_config:
            return llm_config
            
        # Wrap each tool while preserving exact structure
        llm_config["tools"] = [
            cls.wrap_openai_tool(tool) 
            for tool in llm_config["tools"]
        ]
        
        return llm_config

    @classmethod
    def adapt_llm_config(cls, config: Dict) -> Dict:
        """Convert function format based on the model type."""
        try:
            model_type = config.get("config_list", [{}])[0].get("api_type", "")
            tools = config.get("tools", [])
            
            if model_type == "google":
                # Convert OpenAI format to Gemini format
                converted_tools = []
                for tool in tools:
                    if tool.get("type") == "function":
                        converted_tool = cls.openai_to_gemini(tool)
                        logger.info(f"Converted tool format: {json.dumps(converted_tool, indent=2)}")
                        converted_tools.append(converted_tool)
                config["tools"] = converted_tools
            
            return config
        except Exception as e:
            logger.error(f"Error adapting config: {e}")
            return config
