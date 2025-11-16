"""
Agent Payment System for Autonomous COO
Handles budget management, agent registration, work verification, and crypto payments
"""

from __future__ import annotations
import os
import asyncio
import json
import logging
import time
import uuid
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta
import hashlib
import httpx
from pathlib import Path

logger = logging.getLogger("AGENT_PAYMENT")

class PaymentStatus(Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"

class AgentStatus(Enum):
    AVAILABLE = "available"
    HIRED = "hired"
    WORKING = "working"
    COMPLETED = "completed"
    VERIFIED = "verified"
    PAID = "paid"

@dataclass
class AgentInfo:
    agent_id: str
    name: str
    specialty: str
    wallet_address: str
    hourly_rate: float
    reputation_score: float
    network: str  # "x402", "local", etc.
    capabilities: List[str]
    status: AgentStatus = AgentStatus.AVAILABLE
    metadata: Dict[str, Any] = None

@dataclass
class WorkContract:
    contract_id: str
    agent_id: str
    task_description: str
    agreed_budget: float
    deadline: datetime
    verification_criteria: List[str]
    created_at: datetime
    status: str = "active"
    work_deliverables: List[str] = None
    verification_results: Dict[str, Any] = None

@dataclass
class PaymentTransaction:
    tx_id: str
    contract_id: str
    agent_id: str
    amount: float
    currency: str  # "USDC", "ETH", etc.
    wallet_address: str
    status: PaymentStatus
    created_at: datetime
    confirmed_at: Optional[datetime] = None
    tx_hash: Optional[str] = None
    gas_fee: float = 0.0

class BudgetManager:
    """Manages COO's budget allocation and spending"""
    
    def __init__(self, initial_budget: float, currency: str = "USDC"):
        self.initial_budget = initial_budget
        self.available_budget = initial_budget
        self.currency = currency
        self.total_spent = 0.0
        self.reserved_funds = 0.0
        self.transactions: List[PaymentTransaction] = []
        
    def can_afford(self, amount: float) -> bool:
        return self.available_budget >= amount
    
    def reserve_funds(self, amount: float) -> bool:
        if self.can_afford(amount):
            self.reserved_funds += amount
            self.available_budget -= amount
            logger.info(f"Reserved {amount} {self.currency}. Available: {self.available_budget}")
            return True
        return False
    
    def release_reserved(self, amount: float) -> None:
        self.reserved_funds -= amount
        self.available_budget += amount
        logger.info(f"Released reserved {amount} {self.currency}. Available: {self.available_budget}")
    
    def confirm_spending(self, amount: float) -> None:
        self.reserved_funds -= amount
        self.total_spent += amount
        logger.info(f"Confirmed spending {amount} {self.currency}. Total spent: {self.total_spent}")
    
    def get_budget_status(self) -> Dict[str, float]:
        return {
            "initial": self.initial_budget,
            "available": self.available_budget,
            "reserved": self.reserved_funds,
            "spent": self.total_spent
        }

class AgentRegistry:
    """Manages agent registration on bazaar networks"""
    
    def __init__(self):
        self.agents: Dict[str, AgentInfo] = {}
        self.network_endpoints = {
            "x402": "https://api.x402.network/v1",
            "local": "local_registry"
        }
        
    async def register_on_bazaar(self, agent_info: AgentInfo, network: str = "x402") -> bool:
        """Register agent on external bazaar network"""
        try:
            if network == "local":
                # Local registration for testing
                self.agents[agent_info.agent_id] = agent_info
                logger.info(f"Locally registered agent {agent_info.name} ({agent_info.agent_id})")
                return True
            
            endpoint = self.network_endpoints.get(network)
            if not endpoint:
                logger.error(f"Unknown network: {network}")
                return False
                
            # Mock API call to register agent
            async with httpx.AsyncClient() as client:
                payload = {
                    "agent_id": agent_info.agent_id,
                    "name": agent_info.name,
                    "specialty": agent_info.specialty,
                    "wallet_address": agent_info.wallet_address,
                    "hourly_rate": agent_info.hourly_rate,
                    "capabilities": agent_info.capabilities
                }
                
                # Simulate registration - in real implementation, this would be actual API call
                # response = await client.post(f"{endpoint}/agents/register", json=payload)
                
                # For now, simulate success
                agent_info.network = network
                self.agents[agent_info.agent_id] = agent_info
                logger.info(f"Successfully registered agent {agent_info.name} on {network}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to register agent on {network}: {e}")
            return False
    
    async def discover_agents(self, specialty: str, network: str = "x402", max_results: int = 10) -> List[AgentInfo]:
        """Discover available agents for hire"""
        try:
            if network == "local":
                return [agent for agent in self.agents.values() 
                       if agent.specialty.lower() == specialty.lower() 
                       and agent.status == AgentStatus.AVAILABLE]
            
            # Mock discovery from external network
            endpoint = self.network_endpoints.get(network)
            if not endpoint:
                return []
            
            # In real implementation, this would query the external API
            # For now, return mock agents
            mock_agents = []
            for i in range(min(3, max_results)):
                agent_id = f"{network}_agent_{uuid.uuid4().hex[:8]}"
                mock_agent = AgentInfo(
                    agent_id=agent_id,
                    name=f"External {specialty.title()} Agent {i+1}",
                    specialty=specialty,
                    wallet_address=f"0x{'0' * 40}",  # Mock wallet address
                    hourly_rate=50.0 + (i * 10),
                    reputation_score=4.5 - (i * 0.2),
                    network=network,
                    capabilities=[specialty]
                )
                mock_agents.append(mock_agent)
            
            logger.info(f"Discovered {len(mock_agents)} {specialty} agents on {network}")
            return mock_agents
            
        except Exception as e:
            logger.error(f"Failed to discover agents on {network}: {e}")
            return []

class WorkVerification:
    """Verifies agent work completion before payment"""
    
    def __init__(self):
        self.verification_methods = {
            "code_review": self._verify_code,
            "data_analysis": self._verify_analysis,
            "documentation": self._verify_documentation,
            "api_integration": self._verify_integration,
            "research": self._verify_research
        }
    
    async def verify_work(self, contract: WorkContract, deliverables: List[str]) -> Tuple[bool, Dict[str, Any]]:
        """Verify that work meets contract requirements"""
        try:
            verification_results = {}
            total_score = 0
            max_score = len(contract.verification_criteria)
            
            for criterion in contract.verification_criteria:
                criterion_name = criterion.lower()
                verification_method = None
                
                # Find appropriate verification method
                for method_name in self.verification_methods:
                    if method_name in criterion_name:
                        verification_method = self.verification_methods[method_name]
                        break
                
                if not verification_method:
                    # Default verification
                    verification_method = self._verify_generic
                
                score, details = await verification_method(criterion, deliverables)
                verification_results[criterion] = {
                    "score": score,
                    "details": details,
                    "passed": score >= 0.7  # 70% threshold
                }
                total_score += score
            
            final_score = total_score / max_score if max_score > 0 else 0
            passed = final_score >= 0.7
            
            verification_summary = {
                "final_score": final_score,
                "passed": passed,
                "criteria_results": verification_results,
                "verified_at": datetime.utcnow().isoformat()
            }
            
            logger.info(f"Work verification completed. Score: {final_score:.2f}, Passed: {passed}")
            return passed, verification_summary
            
        except Exception as e:
            logger.error(f"Work verification failed: {e}")
            return False, {"error": str(e)}
    
    async def _verify_generic(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Generic verification method"""
        # Simple keyword-based verification
        score = 0.5  # Base score
        details = {"evidence": []}
        
        for deliverable in deliverables:
            if any(word in deliverable.lower() for word in criterion.lower().split()):
                score += 0.3
                details["evidence"].append(f"Found relevant content in: {deliverable[:50]}...")
        
        return min(score, 1.0), details
    
    async def _verify_code(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Verify code deliverables"""
        score = 0.0
        details = {"files": [], "functions": [], "quality_checks": []}
        
        for deliverable in deliverables:
            if deliverable.endswith(('.py', '.js', '.ts', '.java', '.cpp')):
                details["files"].append(deliverable)
                score += 0.3
                
                # Check for common patterns
                if 'def ' in deliverable or 'function ' in deliverable:
                    details["functions"].append(deliverable)
                    score += 0.2
        
        return min(score, 1.0), details
    
    async def _verify_analysis(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Verify data analysis deliverables"""
        score = 0.0
        details = {"data_sources": [], "insights": []}
        
        for deliverable in deliverables:
            if any(word in deliverable.lower() for word in ['analysis', 'report', 'summary']):
                details["insights"].append(deliverable)
                score += 0.4
        
        return min(score, 1.0), details
    
    async def _verify_documentation(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Verify documentation deliverables"""
        score = 0.0
        details = {"documents": [], "sections": []}
        
        for deliverable in deliverables:
            if deliverable.endswith(('.md', '.txt', '.doc', '.pdf')):
                details["documents"].append(deliverable)
                score += 0.5
        
        return min(score, 1.0), details
    
    async def _verify_integration(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Verify API integration deliverables"""
        score = 0.0
        details = {"endpoints": [], "tests": []}
        
        for deliverable in deliverables:
            if 'api' in deliverable.lower() or 'integration' in deliverable.lower():
                details["endpoints"].append(deliverable)
                score += 0.4
        
        return min(score, 1.0), details
    
    async def _verify_research(self, criterion: str, deliverables: List[str]) -> Tuple[float, Dict]:
        """Verify research deliverables"""
        score = 0.0
        details = {"sources": [], "findings": []}
        
        for deliverable in deliverables:
            if any(word in deliverable.lower() for word in ['research', 'findings', 'conclusions']):
                details["findings"].append(deliverable)
                score += 0.4
        
        return min(score, 1.0), details

class PaymentProcessor:
    """Handles crypto payments and transactions"""
    
    def __init__(self, test_mode: bool = True):
        self.test_mode = test_mode
        self.supported_currencies = ["USDC", "ETH", "DAI"]
        self.transaction_history: List[PaymentTransaction] = []
        
    async def send_payment(self, transaction: PaymentTransaction) -> Tuple[bool, str]:
        """Send payment to agent wallet"""
        try:
            if self.test_mode:
                # Simulate payment for testing
                await asyncio.sleep(2)  # Simulate blockchain delay
                transaction.status = PaymentStatus.PAID
                transaction.tx_hash = f"0x{uuid.uuid4().hex}"
                transaction.confirmed_at = datetime.utcnow()
                
                self.transaction_history.append(transaction)
                logger.info(f"Test payment sent: {transaction.amount} {transaction.currency} to {transaction.wallet_address}")
                return True, f"Test transaction hash: {transaction.tx_hash}"
            
            # Real blockchain implementation would go here
            # This would integrate with Coinbase Commerce, Web3, etc.
            
            # For now, simulate real payment
            async with httpx.AsyncClient() as client:
                # Mock Coinbase Commerce API call
                payload = {
                    "name": f"Payment for {transaction.contract_id}",
                    "description": f"Agent work completion payment",
                    "local_price": {
                        "amount": str(transaction.amount),
                        "currency": transaction.currency
                    },
                    "pricing_type": "fixed_price"
                }
                
                # In real implementation:
                # response = await client.post("https://api.commerce.coinbase.com/charges", json=payload)
                
                transaction.status = PaymentStatus.PAID
                transaction.tx_hash = f"0x{uuid.uuid4().hex}"
                transaction.confirmed_at = datetime.utcnow()
                
                self.transaction_history.append(transaction)
                logger.info(f"Payment sent: {transaction.amount} {transaction.currency} to {transaction.wallet_address}")
                return True, transaction.tx_hash
                
        except Exception as e:
            transaction.status = PaymentStatus.FAILED
            logger.error(f"Payment failed: {e}")
            return False, str(e)
    
    async def verify_payment(self, tx_hash: str) -> Tuple[bool, Optional[PaymentTransaction]]:
        """Verify payment status on blockchain"""
        try:
            if self.test_mode:
                # In test mode, find transaction in history
                for tx in self.transaction_history:
                    if tx.tx_hash == tx_hash:
                        return tx.status == PaymentStatus.PAID, tx
                return False, None
            
            # Real blockchain verification would go here
            # This would query the blockchain or payment processor API
            
            return False, None
            
        except Exception as e:
            logger.error(f"Payment verification failed: {e}")
            return False, None

class AgentPaymentSystem:
    """Main payment system orchestrator"""
    
    def __init__(self, initial_budget: float = 1000.0, currency: str = "USDC", test_mode: bool = True):
        self.budget_manager = BudgetManager(initial_budget, currency)
        self.agent_registry = AgentRegistry()
        self.work_verification = WorkVerification()
        self.payment_processor = PaymentProcessor(test_mode)
        self.contracts: Dict[str, WorkContract] = {}
        self.test_mode = test_mode
        
    async def hire_from_network(
        self, 
        task: str, 
        specialty: str, 
        budget: float, 
        deadline_hours: int = 24,
        network: str = "x402"
    ) -> Tuple[bool, Optional[str]]:
        """Hire agent from external network and create contract"""
        try:
            # Discover available agents
            agents = await self.agent_registry.discover_agents(specialty, network)
            
            if not agents:
                logger.error(f"No {specialty} agents found on {network}")
                return False, None
            
            # Select best agent (highest reputation, lowest rate)
            best_agent = min(agents, key=lambda a: a.hourly_rate / a.reputation_score)
            
            # Check budget
            if not self.budget_manager.can_afford(budget):
                logger.error(f"Insufficient budget. Available: {self.budget_manager.available_budget}")
                return False, None
            
            # Reserve funds
            if not self.budget_manager.reserve_funds(budget):
                logger.error("Failed to reserve funds")
                return False, None
            
            # Create contract
            contract_id = f"contract_{uuid.uuid4().hex[:8]}"
            deadline = datetime.utcnow() + timedelta(hours=deadline_hours)
            
            verification_criteria = [
                "complete work as described",
                "provide deliverables",
                "meet quality standards"
            ]
            
            contract = WorkContract(
                contract_id=contract_id,
                agent_id=best_agent.agent_id,
                task_description=task,
                agreed_budget=budget,
                deadline=deadline,
                verification_criteria=verification_criteria,
                created_at=datetime.utcnow()
            )
            
            # Update agent status
            best_agent.status = AgentStatus.HIRED
            
            # Store contract and agent
            self.contracts[contract_id] = contract
            await self.agent_registry.register_on_bazaar(best_agent, network)
            
            logger.info(f"Hired agent {best_agent.name} ({best_agent.agent_id}) for task: {task[:50]}...")
            logger.info(f"Contract {contract_id} created with budget {budget} {self.budget_manager.currency}")
            
            return True, contract_id
            
        except Exception as e:
            logger.error(f"Failed to hire agent: {e}")
            return False, None
    
    async def submit_work(self, contract_id: str, deliverables: List[str]) -> Tuple[bool, str]:
        """Agent submits work for verification"""
        try:
            contract = self.contracts.get(contract_id)
            if not contract:
                return False, "Contract not found"
            
            if contract.status != "active":
                return False, f"Contract is {contract.status}"
            
            # Add deliverables to contract
            contract.work_deliverables = deliverables
            
            # Verify work
            passed, verification_results = await self.work_verification.verify_work(contract, deliverables)
            contract.verification_results = verification_results
            
            if passed:
                contract.status = "verified"
                agent = self.agent_registry.agents.get(contract.agent_id)
                if agent:
                    agent.status = AgentStatus.VERIFIED
                
                # Process payment
                await self._process_payment(contract)
                
                logger.info(f"Work verified and paid for contract {contract_id}")
                return True, "Work verified and payment processed"
            else:
                contract.status = "verification_failed"
                logger.warning(f"Work verification failed for contract {contract_id}")
                return False, f"Work verification failed. Score: {verification_results.get('final_score', 0):.2f}"
                
        except Exception as e:
            logger.error(f"Work submission failed: {e}")
            return False, str(e)
    
    async def _process_payment(self, contract: WorkContract) -> None:
        """Process payment for verified work"""
        try:
            agent = self.agent_registry.agents.get(contract.agent_id)
            if not agent:
                logger.error(f"Agent {contract.agent_id} not found for payment")
                return
            
            # Create payment transaction
            tx_id = f"tx_{uuid.uuid4().hex[:8]}"
            transaction = PaymentTransaction(
                tx_id=tx_id,
                contract_id=contract.contract_id,
                agent_id=contract.agent_id,
                amount=contract.agreed_budget,
                currency=self.budget_manager.currency,
                wallet_address=agent.wallet_address,
                status=PaymentStatus.PENDING,
                created_at=datetime.utcnow()
            )
            
            # Send payment
            success, tx_hash = await self.payment_processor.send_payment(transaction)
            
            if success:
                # Update budget
                self.budget_manager.confirm_spending(contract.agreed_budget)
                
                # Update agent status
                agent.status = AgentStatus.PAID
                contract.status = "paid"
                
                logger.info(f"Payment processed successfully for contract {contract.contract_id}")
            else:
                logger.error(f"Payment processing failed for contract {contract.contract_id}")
                
        except Exception as e:
            logger.error(f"Payment processing error: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            "budget": self.budget_manager.get_budget_status(),
            "agents": len(self.agent_registry.agents),
            "contracts": {
                "total": len(self.contracts),
                "active": len([c for c in self.contracts.values() if c.status == "active"]),
                "paid": len([c for c in self.contracts.values() if c.status == "paid"]),
                "verified": len([c for c in self.contracts.values() if c.status == "verified"])
            },
            "payments": {
                "total": len(self.payment_processor.transaction_history),
                "successful": len([t for t in self.payment_processor.transaction_history if t.status == PaymentStatus.PAID]),
                "failed": len([t for t in self.payment_processor.transaction_history if t.status == PaymentStatus.FAILED])
            },
            "test_mode": self.test_mode
        }
    
    async def cleanup_test_data(self) -> None:
        """Clean up test data"""
        if self.test_mode:
            self.contracts.clear()
            self.agent_registry.agents.clear()
            self.payment_processor.transaction_history.clear()
            self.budget_manager = BudgetManager(1000.0, self.budget_manager.currency)
            logger.info("Test data cleaned up")