# Custom Pipedrive API Token Integration
# This bypasses Composio's complex OAuth setup and uses API tokens directly
# 
# Complete Pipedrive API client for accessing all valuable CRM data:
# - Deals and pipeline management
# - Persons and contacts  
# - Organizations and companies
# - Activities and interactions
# - Notes and communication history
# - Products and catalogs
# - Files and documents
# - Users and team management
# - Webhooks and real-time triggers

import os
import httpx
from typing import Dict, Any, Optional, List
import json
import logging
from datetime import datetime

logger = logging.getLogger("custom_pipedrive")

class CustomPipedriveClient:
    """Simple Pipedrive client using API tokens instead of OAuth."""
    
    def __init__(self, company_domain: str, api_token: str):
        # Clean the domain to extract just the company name
        # Handle various input formats: 'company', 'company.pipedrive.com', 'https://company.pipedrive.com'
        logger.info(f"DEBUG: CustomPipedriveClient received company_domain: '{company_domain}'")
        self.company_domain = company_domain.replace('.pipedrive.com', '').replace('https://', '').replace('http://', '')
        logger.info(f"DEBUG: Cleaned company_domain to: '{self.company_domain}'")
        self.api_token = api_token
        self.base_url = f"https://{self.company_domain}.pipedrive.com/api/v1"
        logger.info(f"DEBUG: Final base_url: '{self.base_url}'")
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
    
    async def test_connection(self) -> Dict[str, Any]:
        """Test if the API token and domain work."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/users/me",
                    params={"api_token": self.api_token},
                    headers=self.headers,
                    timeout=10
                )
                if response.status_code == 200:
                    user_data = response.json()
                    return {
                        "success": True,
                        "message": f"Connected to Pipedrive as {user_data.get('data', {}).get('name', 'Unknown')}",
                        "company_domain": self.company_domain
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Authentication failed. Status: {response.status_code}"
                    }
        except Exception as e:
            return {
                "success": False,
                "error": f"Connection failed: {str(e)}"
            }
    
    async def get_deals(self, limit: int = 50, status: str = "open") -> Dict[str, Any]:
        """Get deals from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {
                    "api_token": self.api_token,
                    "limit": limit,
                    "status": status
                }
                response = await client.get(
                    f"{self.base_url}/deals",
                    params=params,
                    headers=self.headers,
                    timeout=30
                )
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "success": True,
                        "deals": data.get("data", []),
                        "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Failed to get deals. Status: {response.status_code}"
                    }
        except Exception as e:
            return {
                "success": False,
                "error": f"Error getting deals: {str(e)}"
            }
    
    async def get_persons(self, limit: int = 50) -> Dict[str, Any]:
        """Get persons from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {
                    "api_token": self.api_token,
                    "limit": limit
                }
                response = await client.get(
                    f"{self.base_url}/persons",
                    params=params,
                    headers=self.headers,
                    timeout=30
                )
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "success": True,
                        "persons": data.get("data", []),
                        "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Failed to get persons. Status: {response.status_code}"
                    }
        except Exception as e:
            return {
                "success": False,
                "error": f"Error getting persons: {str(e)}"
            }
    
    # === COMPREHENSIVE PIPEDRIVE DATA FUNCTIONS ===
    
    async def get_organizations(self, limit: int = 50) -> Dict[str, Any]:
        """Get organizations from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token, "limit": limit}
                response = await client.get(f"{self.base_url}/organizations", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "organizations": data.get("data", []), "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to get organizations. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting organizations: {str(e)}"}
    
    async def get_activities(self, limit: int = 50, activity_type: Optional[str] = None) -> Dict[str, Any]:
        """Get activities from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token, "limit": limit}
                if activity_type:
                    params["type"] = activity_type
                response = await client.get(f"{self.base_url}/activities", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "activities": data.get("data", []), "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to get activities. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting activities: {str(e)}"}
    
    async def get_notes(self, limit: int = 50) -> Dict[str, Any]:
        """Get notes from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token, "limit": limit}
                response = await client.get(f"{self.base_url}/notes", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "notes": data.get("data", []), "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to get notes. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting notes: {str(e)}"}
    
    async def get_products(self, limit: int = 50) -> Dict[str, Any]:
        """Get products from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token, "limit": limit}
                response = await client.get(f"{self.base_url}/products", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "products": data.get("data", []), "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to get products. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting products: {str(e)}"}
    
    async def get_files(self, limit: int = 50) -> Dict[str, Any]:
        """Get files from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token, "limit": limit}
                response = await client.get(f"{self.base_url}/files", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "files": data.get("data", []), "total": data.get("additional_data", {}).get("pagination", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to get files. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting files: {str(e)}"}
    
    async def get_users(self) -> Dict[str, Any]:
        """Get users from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token}
                response = await client.get(f"{self.base_url}/users", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "users": data.get("data", []), "total": len(data.get("data", []))}
                else:
                    return {"success": False, "error": f"Failed to get users. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting users: {str(e)}"}
    
    async def get_pipelines(self) -> Dict[str, Any]:
        """Get pipelines from Pipedrive."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token}
                response = await client.get(f"{self.base_url}/pipelines", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "pipelines": data.get("data", []), "total": len(data.get("data", []))}
                else:
                    return {"success": False, "error": f"Failed to get pipelines. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting pipelines: {str(e)}"}
    
    async def get_pipeline_stages(self, pipeline_id: int) -> Dict[str, Any]:
        """Get stages for a specific pipeline."""
        try:
            async with httpx.AsyncClient() as client:
                params = {"api_token": self.api_token}
                response = await client.get(f"{self.base_url}/pipelines/{pipeline_id}/stages", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "stages": data.get("data", []), "total": len(data.get("data", []))}
                else:
                    return {"success": False, "error": f"Failed to get pipeline stages. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error getting pipeline stages: {str(e)}"}
    
    async def search_all(self, term: str, item_types: Optional[List[str]] = None) -> Dict[str, Any]:
        """Search across all Pipedrive entities."""
        try:
            async with httpx.AsyncClient() as client:
                params = {
                    "api_token": self.api_token,
                    "term": term,
                    "item_type": ",".join(item_types) if item_types else "deal,person,organization,product,note"
                }
                response = await client.get(f"{self.base_url}/itemSearch", params=params, headers=self.headers, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    return {"success": True, "results": data.get("data", {}), "total": data.get("additional_data", {}).get("total_items", 0)}
                else:
                    return {"success": False, "error": f"Failed to search. Status: {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": f"Error searching: {str(e)}"}

# Usage examples for the COO system
async def connect_pipedrive_simple(company_domain: str, api_token: str) -> str:
    """Simple Pipedrive connection that users can understand."""
    logger.info(f"DEBUG connect_pipedrive_simple: Received company_domain: '{company_domain}'")
    client = CustomPipedriveClient(company_domain, api_token)
    result = await client.test_connection()
    
    if result["success"]:
        return f"✅ Successfully connected to Pipedrive ({result['company_domain']}). Ready to manage deals and contacts!"
    else:
        return f"❌ Failed to connect to Pipedrive: {result['error']}. Please check your company domain and API token."

async def get_pipedrive_deals_simple(company_domain: str, api_token: str) -> str:
    """Get deals using simple API token authentication."""
    client = CustomPipedriveClient(company_domain, api_token)
    deals_result = await client.get_deals()
    
    if deals_result["success"]:
        deals = deals_result["deals"]
        if deals:
            return f"Found {len(deals)} deals. Recent deals:\n" + "\n".join([
                    f"• {deal.get('title', 'No title')} - ${deal.get('value', 0)} ({deal.get('status', 'No status')})"
                    for deal in deals[:5]
                ])
        else:
            return "No deals found in your Pipedrive account."
    else:
        return f"Failed to get deals: {deals_result['error']}"

# Instructions for users:
USER_INSTRUCTIONS = """
To connect your Pipedrive account:

Option 1 - Direct Link:
1. Go to: https://[your-company].pipedrive.com/settings/api
2. Copy your "API token" 

Option 2 - Navigation:
1. Log into your Pipedrive account
2. Click your profile picture → "Settings" → "API" (in the left menu)
3. Copy your "API token"

4. Then provide:
   - Your company domain (e.g., "mycompany.pipedrive.com")
   - The API token you copied

We'll handle the rest! No OAuth apps, no client secrets, no technical setup required.
"""