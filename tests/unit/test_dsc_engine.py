from src import dsc_engine
import pytest
from eth.codecs.abi.exceptions import EncodeError
from tests.conftest import COLLATERAL_AMOUNT
import boa
from eth_utils import to_wei

def test_reverts_if_token_lengths_are_different(dsc, eth_usd, btc_usd, weth, wbtc):
    with pytest.raises(EncodeError):
        dsc_engine.deploy([wbtc, weth, weth], [eth_usd, btc_usd], dsc.address)

def test_deploy_works(dsc, eth_usd, btc_usd, weth, wbtc):
    engine = dsc_engine.deploy([wbtc, weth], [btc_usd, eth_usd], dsc.address)

    assert engine.token_to_price_feed(wbtc.address) == btc_usd.address
    assert engine.token_to_price_feed(weth.address) == eth_usd.address

def test_reverts_if_collateral_zero(some_user, weth, dsce):
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        with boa.reverts():
            dsce.deposit_collateral(weth, 0)

def test_deposit_collateral_works(some_user, weth, dsce):
    amount = to_wei(10, "ether")

    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_collateral(weth.address, amount)
    assert weth.balanceOf(dsce.address) == amount
    assert dsce.user_to_token_to_amount_deposited(some_user, weth.address) == amount

def test_deposit_and_mint_works(dsce, weth, some_user):
    amount_dsc = 100
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_and_mint(weth.address, COLLATERAL_AMOUNT, amount_dsc)
    assert dsce.user_to_dsc_minted(some_user) == amount_dsc
    assert dsce.user_to_token_to_amount_deposited(some_user, weth.address) == COLLATERAL_AMOUNT

def test_mint_works(dsce, weth, some_user):
    amount_dsc = 100
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_collateral(weth.address, COLLATERAL_AMOUNT)
        dsce.mint_dsc(amount_dsc)
    assert dsce.user_to_dsc_minted(some_user) == amount_dsc

def test_redeem_collateral(dsce, weth, some_user):
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_collateral(weth.address, COLLATERAL_AMOUNT)
        dsce.redeem_collateral(weth.address, COLLATERAL_AMOUNT)
    assert weth.balanceOf(dsce.address) == 0
    assert weth.balanceOf(some_user) == COLLATERAL_AMOUNT

def test_redeem_for_dsc(dsce, weth, some_user, dsc):
    amount_dsc = 100
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_and_mint(weth.address, COLLATERAL_AMOUNT, amount_dsc)
        dsc.approve(dsce, amount_dsc)
        dsce.redeem_for_dsc(weth.address, COLLATERAL_AMOUNT, amount_dsc)

    assert weth.balanceOf(some_user) == COLLATERAL_AMOUNT
    assert dsce.user_to_dsc_minted(some_user) == 0

def test_burn_dsc(dsce, weth, some_user, dsc):
    amount_dsc = 100
    amount_dsc_burn = 50
    with boa.env.prank(some_user):
        weth.approve(dsce, COLLATERAL_AMOUNT)
        dsce.deposit_and_mint(weth.address, COLLATERAL_AMOUNT, amount_dsc)
        dsc.approve(dsce, amount_dsc_burn)
        dsce.burn_dsc(amount_dsc_burn)
    
    assert dsce.user_to_dsc_minted(some_user) == 50

def test_liquidation(dsce, weth, some_user, eth_usd, dsc, other_user):
    amount_collateral = to_wei(10, "ether")
    amount_dsc = to_wei(8_000, "ether")  # safe initially

    # Step 1: Borrower deposits & mints safely
    with boa.env.prank(some_user):
        weth.approve(dsce.address, amount_collateral)
        dsce.deposit_and_mint(weth.address, amount_collateral, amount_dsc)

        # Transfer DSC to liquidator
        debt_to_cover = amount_dsc // 2
        dsc.transfer(other_user, debt_to_cover)

    # Step 2: Crash the ETH price
    eth_usd.updateAnswer(1500 * 10**8)

    # Step 3: Liquidator liquidates
    with boa.env.prank(other_user):
        dsc.approve(dsce.address, debt_to_cover)
        dsce.liquidate(weth.address, some_user, debt_to_cover)

    # Step 4: Post-conditions
    assert dsce.user_to_dsc_minted(some_user) == amount_dsc - debt_to_cover
    assert weth.balanceOf(other_user) > 0  # liquidator rewarded


    


    