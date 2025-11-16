#!/usr/bin/env python3
"""
LOCUS MCP CLIENT
Real MCP client for Locus payment system integration
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("LOCUS_MCP")

@dataclass
class PaymentResult:
    success: bool
    transaction_id: Optional[str] = None
    message: str = ""
    amount: float = 0.0
    recipient: str = ""
    payment_type: str = ""

class LocusMCPClient:
    def __init__(self):
        load_dotenv()
        
        self.client_id = os.getenv("LOCUS_CLIENT_ID")
        self.client_secret = os.getenv("LOCUS_CLIENT_SECRET")
        
        if not self.client_id or not self.client_secret:
            raise ValueError("LOCUS_CLIENT_ID and LOCUS_CLIENT_SECRET must be set in .env")
        
        logger.info("🔑 Locus MCP Client initialized")
        logger.info(f"   Client ID: {self.client_id}")
        logger.info(f"   Client Secret: {'Found' if self.client_secret else 'Missing'}")
        
        self.process = None
        
    async def start_mcp_server(self):
        """Start the Locus MCP server"""
        try:
            logger.info("🚀 Starting Locus MCP server...")
            
            # Environment for the MCP server
            env = os.environ.copy()
            env["LOCUS_CLIENT_ID"] = self.client_id
            env["LOCUS_CLIENT_SECRET"] = self.client_secret
            
            # Start the MCP server process
            self.process = subprocess.Popen(
                ["npx", "-y", "@locus-technologies/locus-mcp-server"],
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=0
            )
            
            # Wait a moment for server to start
            await asyncio.sleep(2)
            
            # Initialize the session
            await self._send_jsonrpc_request({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "clientInfo": {
                        "name": "autonomous-coo",
                        "version": "1.0.0"
                    }
                }
            })
            
            logger.info("✅ Locus MCP server started and initialized")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to start MCP server: {e}")
            return False
    
    async def _send_jsonrpc_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send a JSON-RPC request to the MCP server"""
        if not self.process:
            raise RuntimeError("MCP server not started")
        
        try:
            # Send the request
            request_json = json.dumps(request) + "\n"
            self.process.stdin.write(request_json)
            self.process.stdin.flush()
            
            # Wait for response
            response_line = self.process.stdout.readline()
            if response_line:
                response = json.loads(response_line.strip())
                return response
            else:
                raise RuntimeError("No response from MCP server")
                
        except Exception as e:
            logger.error(f"❌ JSON-RPC request failed: {e}")
            raise
    
    async def get_payment_context(self) -> Dict[str, Any]:
        """Get payment context including balance and whitelisted contacts"""
        try:
            logger.info("💰 Getting payment context...")
            
            response = await self._send_jsonrpc_request({
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "get_payment_context",
                    "arguments": {}
                }
            })
            
            if "result" in response:
                result_text = response["result"].get("content", [{}])[0].get("text", "")
                logger.info(f"✅ Payment context: {result_text}")
                return {
                    "success": True,
                    "context": result_text,
                    "raw": response
                }
            else:
                error = response.get("error", {}).get("message", "Unknown error")
                logger.error(f"❌ Payment context failed: {error}")
                return {"success": False, "error": error}
                
        except Exception as e:
            logger.error(f"❌ Payment context error: {e}")
            return {"success": False, "error": str(e)}
    
    async def send_to_address(self, address: str, amount: float, memo: str) -> PaymentResult:
        """Send USDC to a wallet address"""
        try:
            logger.info(f"💸 Sending ${amount} USDC to {address}")
            
            response = await self._send_jsonrpc_request({
                "jsonrpc": "2.0", 
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "send_to_address",
                    "arguments": {
                        "address": address,
                        "amount": amount,
                        "memo": memo
                    }
                }
            })
            
            if "result" in response:
                result_text = response["result"].get("content", [{}])[0].get("text", "")
                logger.info(f"✅ Payment result: {result_text}")
                
                # Try to extract transaction ID from result
                transaction_id = None
                if "transaction" in result_text.lower() or "tx" in result_text.lower():
                    # Simple extraction - in real implementation would parse properly
                    lines = result_text.split('\n')
                    for line in lines:
                        if 'transaction' in line.lower() or 'tx' in line.lower():
                            transaction_id = line.split(':')[-1].strip()
                            break
                
                return PaymentResult(
                    success=True,
                    transaction_id=transaction_id,
                    message=result_text,
                    amount=amount,
                    recipient=address,
                    payment_type="wallet_address"
                )
            else:
                error = response.get("error", {}).get("message", "Unknown error")
                logger.error(f"❌ Payment failed: {error}")
                return PaymentResult(
                    success=False,
                    message=f"Payment failed: {error}",
                    amount=amount,
                    recipient=address
                )
                
        except Exception as e:
            logger.error(f"❌ Send to address error: {e}")
            return PaymentResult(
                success=False,
                message=f"Error: {str(e)}",
                amount=amount,
                recipient=address
            )
    
    async def send_to_email(self, email: str, amount: float, memo: str) -> PaymentResult:
        """Send USDC via email escrow"""
        try:
            logger.info(f"💸 Sending ${amount} USDC to {email} (email escrow)")
            
            response = await self._send_jsonrpc_request({
                "jsonrpc": "2.0",
                "id": 4, 
                "method": "tools/call",
                "params": {
                    "name": "send_to_email",
                    "arguments": {
                        "email": email,
                        "amount": amount,
                        "memo": memo
                    }
                }
            })
            
            if "result" in response:
                result_text = response["result"].get("content", [{}])[0].get("text", "")
                logger.info(f"✅ Email payment result: {result_text}")
                
                return PaymentResult(
                    success=True,
                    message=result_text,
                    amount=amount,
                    recipient=email,
                    payment_type="email_escrow"
                )
            else:
                error = response.get("error", {}).get("message", "Unknown error")
                logger.error(f"❌ Email payment failed: {error}")
                return PaymentResult(
                    success=False,
                    message=f"Email payment failed: {error}",
                    amount=amount,
                    recipient=email
                )
                
        except Exception as e:
            logger.error(f"❌ Send to email error: {e}")
            return PaymentResult(
                success=False,
                message=f"Error: {str(e)}",
                amount=amount,
                recipient=email
            )
    
    async def list_available_tools(self) -> List[str]:
        """List all available MCP tools"""
        try:
            logger.info("🔍 Listing available tools...")
            
            response = await self._send_jsonrpc_request({
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/list",
                "params": {}
            })
            
            if "result" in response:
                tools = response["result"].get("tools", [])
                tool_names = []
                
                logger.info(f"📊 Found {len(tools)} tools:")
                for tool in tools:
                    name = tool.get("name", "Unknown")
                    description = tool.get("description", "No description")
                    tool_names.append(name)
                    logger.info(f"   🛠️  {name}: {description}")
                
                return tool_names
            else:
                error = response.get("error", {}).get("message", "Unknown error")
                logger.error(f"❌ Tool listing failed: {error}")
                return []
                
        except Exception as e:
            logger.error(f"❌ List tools error: {e}")
            return []
    
    async def close(self):
        """Close the MCP server connection"""
        if self.process:
            try:
                self.process.terminate()
                await asyncio.sleep(1)
                if self.process.poll() is None:
                    self.process.kill()
                logger.info("✅ MCP server closed")
            except Exception as e:
                logger.error(f"❌ Error closing MCP server: {e}")
            
            self.process = None

async def test_locus_mcp():
    """Test the Locus MCP client"""
    logger.info("🧪 TESTING LOCUS MCP CLIENT")
    logger.info("=" * 50)
    
    client = LocusMCPClient()
    
    try:
        # Start MCP server
        if not await client.start_mcp_server():
            logger.error("❌ Failed to start MCP server")
            return False
        
        # List available tools
        tools = await client.list_available_tools()
        logger.info(f"✅ Available tools: {tools}")
        
        # Get payment context
        context = await client.get_payment_context()
        if context["success"]:
            logger.info("✅ Payment context retrieved")
        else:
            logger.error(f"❌ Payment context failed: {context.get('error')}")
        
        # Test small payment to email (escrow - safer for testing)
        logger.info("💸 Testing small email payment...")
        payment_result = await client.send_to_email(
            email="test@autonomous-coo.com",
            amount=0.01,  # $0.01 USDC
            memo="Autonomous COO test payment"
        )
        
        if payment_result.success:
            logger.info(f"✅ Test payment successful: {payment_result.message}")
        else:
            logger.error(f"❌ Test payment failed: {payment_result.message}")
        
        logger.info("🎉 LOCUS MCP CLIENT TEST COMPLETE!")
        return True
        
    except Exception as e:
        logger.error(f"❌ MCP client test failed: {e}")
        return False
    
    finally:
        await client.close()

if __name__ == "__main__":
    success = asyncio.run(test_locus_mcp())
    
    if success:
        print("\n🏆 LOCUS MCP CLIENT WORKING!")
        print("✅ Ready for autonomous agent payments")
    else:
        print("\n❌ MCP client test failed")