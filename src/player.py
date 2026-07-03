from hand import Hand


class Player:
    def __init__(self, number : int, stackSize: int):
        self.number = number
        self.stackSize = stackSize
        self.hand : Hand = Hand([])
        self.folded : bool = False
        self.allIn : bool = False
        self.betThisStreet : int = 0
        self.totalBetThisHand : int = 0
        self.actedThisStreet : bool = False

    def __str__(self):
        return f"P{self.number}: Stack: {self.stackSize}"

    def resetForHand(self):
        self.hand = Hand([])
        self.folded = False
        self.allIn = False
        self.betThisStreet = 0
        self.totalBetThisHand = 0
        self.actedThisStreet = False

    def resetForStreet(self):
        self.betThisStreet = 0
        self.actedThisStreet = False

    def commitChips(self, amount : int) -> int:
        committed = min(amount, self.stackSize)
        self.stackSize -= committed
        self.betThisStreet += committed
        self.totalBetThisHand += committed
        if self.stackSize == 0:
            self.allIn = True
        return committed
