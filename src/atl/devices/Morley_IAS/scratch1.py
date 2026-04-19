class Singleton:
    def __new__(cls):
        if not hasattr(cls, 'instance'):
            cls.instance = super(Singleton, cls).__new__(cls)
        # noinspection PyUnresolvedReferences
        return cls.instance


if __name__ == "__main__":
    o1 = Singleton()
    o1.x = 5
    o2 = Singleton()
    print(o2.x)
    o2.y = 10
    print(o1.y)
    print('o1 = o2:', o1 == o2)
    print('o1 is a singleton?', isinstance(o1, Singleton))
