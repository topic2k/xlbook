import configparser

config = configparser.ConfigParser()
config.read(r"D:\ATLogger4\src\atl\devices\Morley_IAS\Tews.cpo")
print(config.sections())
