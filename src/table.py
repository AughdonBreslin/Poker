from typing import List
from enum import Enum

from card import Card
from player import Player
from hand import Hand
from board import Board
import evaluator as ev


class Street(Enum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3


class Table():
    def __init__(self, numPlayers : int = 6, buttonPosition : int = 0, hands : List[Hand] = [], board : List[Card] = [],
                 startingStack : int = 0, smallBlind : int = 0, bigBlind : int = 0):
        if hands:
            self.numPlayers = len(hands)
        else:
            self.numPlayers = numPlayers
        self.button = buttonPosition
        self.players : List[Player] = [Player(i, startingStack) for i in range(self.numPlayers)]
        if hands:
            for player, hand in zip(self.players, hands):
                player.hand = hand
        self.board = Board(hands, board)

        self.startingStack = startingStack
        self.smallBlind = smallBlind
        self.bigBlind = bigBlind
        self.handNumber = 0
        self.street = None
        self.currentBet = 0
        self.toAct = None
        self.lastRaiseSize = bigBlind

    def __str__(self):
        playerHands = [f"P{i}'s Hand: {hand}" for i, hand in enumerate(self.hands)]
        return '\n'.join(playerHands + [str(self.board)])

    def __len__(self):
        return self.numPlayers

    @property
    def hands(self) -> List[Hand]:
        return [player.hand for player in self.players]

    def addPlayer(self):
        # TODO: addPlayer
        self.players.append(Player(self.numPlayers, self.startingStack))
        self.numPlayers += 1

    def removePlayer(self):
        # TODO: removePlayer
        self.numPlayers -= 1
        self.players.pop()

    def dealToHands(self):
        curPlayer : int = (self.button + 1) % self.numPlayers
        for _ in range(2*self.numPlayers):
            card : Card = self.board.deck.drawCard()
            self.players[curPlayer].hand.append(card)
            curPlayer = (curPlayer + 1) % self.numPlayers

    def givePlayerHand(self, player : int, hand : Hand):
        if player > len(self.players):
            raise UserWarning("Player does not exist.")
        if self.players[player].hand != Hand([]):
            raise UserWarning("Player already has hand.")
        for card in hand:
            if card not in self.board.deck.drawnCards:
                raise UserWarning("Card not in deck.")
            self.board.deck.drawnCards.remove(card)
        self.players[player].hand = hand

    def commenceRound(self):
        self.dealToHands()

        # wait
        self.board.dealToBoard(3)
        # wait
        self.board.dealToBoard()
        # wait
        self.board.dealToBoard()
        # wait

    def simulateRound(self, hands : List[Hand] = None, board : List[Card] = None):
        for i in range(len(hands)):
            self.givePlayerHand(i, hands[i])

        self.board.board = board

    def reset(self):
        self.board.clearBoard()
        for player in self.players:
            player.hand = Hand([])

    def moveButton(self):
        self.button = (1 + self.button) % self.numPlayers

    def startNewHand(self):
        if self.handNumber > 0:
            self.moveButton()
        self.handNumber += 1
        self.board.clearBoard()
        for player in self.players:
            player.resetForHand()
        self.street = Street.PREFLOP
        self.lastRaiseSize = self.bigBlind
        self.dealToHands()
        self._postBlinds()

    def _postBlinds(self):
        sbSeat = self.button
        bbSeat = (self.button + 1) % self.numPlayers
        self.players[sbSeat].commitChips(self.smallBlind)
        self.players[bbSeat].commitChips(self.bigBlind)
        self.currentBet = self.bigBlind
        self.toAct = sbSeat

    def callAmount(self, seat : int) -> int:
        return self.currentBet - self.players[seat].betThisStreet

    def minRaiseTo(self, seat : int) -> int:
        player = self.players[seat]
        return min(self.currentBet + self.lastRaiseSize, player.betThisStreet + player.stackSize)

    def maxRaiseTo(self, seat : int) -> int:
        player = self.players[seat]
        return player.betThisStreet + player.stackSize

    def legalActions(self, seat : int) -> List[str]:
        player = self.players[seat]
        opponent = self.players[1 - seat]
        toCall = self.callAmount(seat)
        actions = ['fold']
        if toCall == 0:
            actions.append('check')
        else:
            actions.append('call')
        if not opponent.allIn and player.stackSize > toCall:
            actions.append('raise')
        return actions

    def applyAction(self, seat : int, action : str, amount : int = None):
        if seat != self.toAct:
            raise ValueError(f"It is not seat {seat}'s turn to act.")
        if action not in self.legalActions(seat):
            raise ValueError(f"{action} is not a legal action for seat {seat}.")

        player = self.players[seat]

        if action == 'fold':
            player.folded = True
        elif action == 'check':
            pass
        elif action == 'call':
            player.commitChips(self.callAmount(seat))
        elif action == 'raise':
            opponent = self.players[1 - seat]
            minTo = self.minRaiseTo(seat)
            maxTo = self.maxRaiseTo(seat)
            if amount is None or amount < minTo or amount > maxTo:
                raise ValueError(f"Raise to {amount} is not legal (min {minTo}, max {maxTo}).")
            raiseSize = amount - self.currentBet
            delta = amount - player.betThisStreet
            player.commitChips(delta)
            self.lastRaiseSize = max(self.lastRaiseSize, raiseSize)
            self.currentBet = player.betThisStreet
            opponent.actedThisStreet = False

        player.actedThisStreet = True
        self.toAct = 1 - seat

    def isBettingRoundComplete(self) -> bool:
        active = [p for p in self.players if not p.folded]
        if len(active) <= 1:
            return True
        contesting = [p for p in active if not p.allIn]
        if not contesting:
            return True
        highestBet = max(p.betThisStreet for p in active)
        return all(p.actedThisStreet and p.betThisStreet == highestBet for p in contesting)

    def _setFirstToActPostflop(self):
        for player in self.players:
            player.resetForStreet()
        self.currentBet = 0
        self.lastRaiseSize = self.bigBlind
        self.toAct = (self.button + 1) % self.numPlayers

    def advanceStreet(self):
        if self.street == Street.PREFLOP:
            self.board.dealToBoard(3)
            self.street = Street.FLOP
        elif self.street == Street.FLOP:
            self.board.dealToBoard()
            self.street = Street.TURN
        elif self.street == Street.TURN:
            self.board.dealToBoard()
            self.street = Street.RIVER
        else:
            raise ValueError("Cannot advance past the river.")
        self._setFirstToActPostflop()

    def isHandComplete(self) -> bool:
        active = [p for p in self.players if not p.folded]
        if len(active) <= 1:
            return True
        return self.street == Street.RIVER and self.isBettingRoundComplete()

    def _returnUncalledExcess(self):
        # Whichever player has put in more chips than the other gets the
        # unmatched difference refunded before the pot is computed. This is
        # unconditional: it applies equally whether the excess comes from a
        # genuine raise, a short stack calling all-in for less than a raw
        # blind, or the blind-size gap on a walk (nobody ever raises, one
        # player folds to just the blinds). In every case, the excess chips
        # were never matched by the opponent, so they were never really "at
        # risk" and belong back in the contributor's stack. On a walk this
        # means the reported pot is the matched amount rather than the full
        # posted total, but the eventual winner's final stack is identical
        # either way, since a sole winner nets the same total whether the
        # excess is refunded first or simply awarded as part of an undivided
        # pot.
        p0, p1 = self.players
        diff = p0.totalBetThisHand - p1.totalBetThisHand
        if diff > 0:
            p0.stackSize += diff
            p0.totalBetThisHand -= diff
        elif diff < 0:
            p1.stackSize += -diff
            p1.totalBetThisHand -= -diff

    def resolveShowdown(self) -> dict:
        self._returnUncalledExcess()
        potTotal = sum(p.totalBetThisHand for p in self.players)
        active = [p for p in self.players if not p.folded]

        if len(active) == 1:
            winner = active[0]
            winner.stackSize += potTotal
            return {'winners': [winner.number], 'pot': potTotal}

        strengths = [ev.determineHandStrength(p.hand.hand, self.board.board) for p in active]
        best = max(strengths)
        winners = [p for p, s in zip(active, strengths) if s == best]
        share = potTotal // len(winners)
        remainder = potTotal - share * len(winners)
        for i, winner in enumerate(winners):
            winner.stackSize += share + (1 if i < remainder else 0)
        return {'winners': [w.number for w in winners], 'pot': potTotal}
